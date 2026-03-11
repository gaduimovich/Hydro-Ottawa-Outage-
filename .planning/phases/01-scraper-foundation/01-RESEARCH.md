# Phase 1: Scraper Foundation - Research

**Researched:** 2026-03-11
**Domain:** Python HTTP scraping of Kubra Storm Center API + SQLite storage
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**Tile Coverage Strategy**
- Prefer fewer HTTP requests over more precise location data — use lower zoom level tiles
- 404 on empty tiles is expected — log a summary at end of cycle ("0 active outages across N tiles checked"), not per-tile
- Gentle throttle between tile requests (e.g., 100-500ms delay) to avoid being blocked

**Error & Retry Behavior**
- If currentState or config API fails: retry 2-3 times with backoff before giving up for this cycle
- Partial tile failures: save successfully fetched markers, log which tiles failed, continue
- Unexpected API response shape: store raw JSON regardless, log warnings for unknown fields/formats
- Bootstrap failure (can't scrape instanceId/viewId from HTML): HALT scraper entirely — stale IDs risk fetching wrong data. Do not fall back to cached values for bootstrap.

**Data Storage Shape**
- Snapshot pattern: outages table + snapshots table + junction table (outage_snapshots)
- Each poll creates a snapshot record; markers link to snapshots where they appeared
- Store BOTH raw JSON blob AND parsed columns per marker — future-proof if Kubra adds fields
- Lat/lng rounded to 4 decimal places (~11m precision) for fingerprinting
- Fingerprint: composite of (start_time, cause, lat_rounded, lng_rounded)
- SQLite WAL mode enabled at DB init
- Raw Kubra values stored verbatim, normalization happens on read

**Logging & Observability**
- Stdout only — no log files (redirect externally if needed)
- Track operational metrics in SQLite (scraper_metrics table): poll count, error count, avg duration, markers fetched — feeds Phase 3 freshness indicator

### Claude's Discretion
- Tile coverage approach (bounding box vs report-derived vs other)
- Exact zoom level for tiles
- Default log verbosity level
- Throttle delay amount between tile requests
- Retry backoff strategy (exponential, linear, etc.)

### Deferred Ideas (OUT OF SCOPE)
None — discussion stayed within phase scope
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| SCRP-01 | System discovers instanceId and viewId from outages.hydroottawa.com bootstrap | Bootstrap HTML scraping section below; SSL scoping pattern documented |
| SCRP-02 | System fetches currentState to get deploymentId and data generation path | Kubra API chain section; URL pattern verified from fgregg/kubra source |
| SCRP-03 | System fetches deployment configuration to get report UUIDs and field schemas | Configuration API URL pattern documented |
| SCRP-04 | System scrapes individual outage markers from cluster tile JSON | Quadkey/tile URL construction with qkh transform verified from source |
| SCRP-05 | System caches stable values (instanceId, viewId, deploymentId, report UUIDs) in SQLite | scraper_state table pattern; restart safety requirement documented |
| SCRP-10 | System handles SSL verification failure on outages.hydroottawa.com without affecting kubra.io requests | Two-client httpx pattern; SSL scoping section documented |
| SCRP-11 | System stores raw Kubra values verbatim in SQLite, normalizing on read | Schema design section; anti-pattern 3 (normalize at write) documented |
</phase_requirements>

---

## Summary

This phase builds a standalone Python scraper that executes the Kubra discovery chain — HTML bootstrap → currentState API → deployment configuration → cluster tile JSON — and stores all outage markers in SQLite. The critical technical complexity is in two areas: the Kubra API chain (URL patterns, quadkey tile construction, and the `qkh` URL transform), and the SQLite schema design (snapshot pattern + fingerprint-based identity that future phases depend on getting right from row 1).

The project has existing pre-research in `.planning/research/` covering the stack, architecture, and pitfalls. This phase research synthesizes those findings into a phase-specific plan, resolves the Kubra API URL details (verified from fgregg/kubra source code), and documents the scraper_state persistence requirements that are unique to Phase 1.

The stack is locked: httpx (not requests) for HTTP with scoped verify=False; stdlib sqlite3 (no ORM); Python 3.12+; uv for dependency management. Phase 1 does NOT include APScheduler (that is Phase 2 — polling loop). Phase 1 produces a single-run scraper that, when executed, fetches live data and writes it to SQLite.

**Primary recommendation:** Build the Kubra client first as a pure HTTP module (no DB dependency), verify it against live endpoints, then layer in the SQLite schema and storage. This order enables live testing of the API chain before any schema decisions are locked.

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| Python | 3.12+ | Runtime | Latest stable; type hints, performance |
| httpx | 0.28.x | HTTP client | sync API, `verify=False` scoped per-Client, connection pooling |
| sqlite3 | stdlib | Storage | No server, single file, WAL mode, shared with phases 2 and 3 |
| mercantile | 1.2.x | Quadkey/tile math | Converts lat/lng bounding boxes to quadkeys; same library fgregg/kubra uses |
| python-dotenv | 1.x | Config | DB path, log level, throttle delay from .env |
| pytest | 8.x | Test runner | Unit tests for parser logic and DB operations |
| pytest-httpx | 0.35.x | Mock HTTP | Intercepts httpx calls in tests; version must match httpx minor |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| uv | latest | Venv + deps | `uv add`, `uv run pytest`; replaces pip+venv |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| httpx | requests | requests works fine; httpx chosen by project decision — do not change |
| mercantile | hand-rolled quadkey math | mercantile is the reference library; hand-rolling is error-prone |
| stdlib sqlite3 | SQLAlchemy | SQLAlchemy adds abstraction the project explicitly rejected |

**Installation:**
```bash
uv add httpx mercantile python-dotenv
uv add --dev pytest pytest-httpx
```

---

## Kubra API Chain

This is the most critical technical knowledge for Phase 1. The full discovery chain must execute in order on every scraper run (with cached values for stable IDs after the first run).

### Step 1: Bootstrap — Get instanceId and viewId (SCRP-01)

**Source:** HTML page at `https://outages.hydroottawa.com`

The page contains a JavaScript config block or network requests that embed the instanceId and viewId as GUIDs. These are stable values that change only when Hydro Ottawa re-deploys their Kubra instance. However, per locked decision, if bootstrap fails the scraper MUST HALT — do not fall back to cached values.

**SSL:** This host fails certificate verification. Use a dedicated httpx Client with `verify=False` ONLY for this request. All kubra.io requests use the default Client with `verify=True`.

```python
# Source: project decision + httpx SSL docs
bootstrap_client = httpx.Client(verify=False)  # hydroottawa.com only
kubra_client = httpx.Client()                   # verify=True (default)
```

Suppress the urllib3 InsecureRequestWarning for the bootstrap client only:
```python
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
```

### Step 2: currentState — Get deploymentId and generation path (SCRP-02)

**URL:**
```
https://kubra.io/stormcenter/api/v1/stormcenters/{instance_id}/views/{view_id}/currentState?preview=false
```

**Response fields of interest:**
- `stormcenterDeploymentId` — the deploymentId needed for configuration
- `interval_generation_data` — the path segment indicating the current data generation; compare to cached value to detect new data
- `updatedAt` — epoch millis of last refresh (use as metadata only; do NOT use as change signal — use `interval_generation_data` path instead)

### Step 3: Configuration — Get report UUIDs and cluster URL template (SCRP-03)

**URL:**
```
https://kubra.io/stormcenter/api/v1/stormcenters/{instance_id}/views/{view_id}/configuration/{deployment_id}?preview=false
```

**Response fields of interest:**
- Report UUIDs (cluster tile layer IDs) — needed to construct tile URLs
- Field schemas — confirm which fields exist in the tile JSON

### Step 4: Cluster Tile Fetch — Get individual outage markers (SCRP-04)

**URL pattern (verified from fgregg/kubra source):**
```
https://kubra.io/{data_path}/public/{layer_id}/{qkh}/{quadkey}.json
```

Where `qkh = quadkey[-3:][::-1]` — the last 3 characters of the quadkey string, reversed.

**Example:** quadkey `"0313102310"` → last 3 chars `"310"` → reversed `"013"` → URL segment `"013"`

**404 handling:** A 404 response means no active outages in that tile. Return an empty list. Never raise an exception on 404.

**Tile coverage strategy (Claude's discretion area — recommendation):**

Use Ottawa's geographic bounding box with `mercantile.tiles()` at zoom level 8. This covers the Ottawa service area with approximately 4-16 tiles depending on the bounding box size, minimizing HTTP requests while covering the full area.

Ottawa approximate bounding box:
- West: -76.4
- South: 45.1
- East: -75.0
- North: 45.7

```python
import mercantile
tiles = list(mercantile.tiles(-76.4, 45.1, -75.0, 45.7, zooms=8))
quadkeys = [mercantile.quadkey(t) for t in tiles]
```

Zoom 8 produces ~4-9 tiles for Ottawa. If a tile returns clustered data (multiple outages represented as a cluster rather than individual markers), recursively fetch sub-tiles at zoom+1 up to max zoom 14. This matches fgregg/kubra's `descend()` pattern.

---

## Architecture Patterns

### Recommended Project Structure

```
hydroOttawa/
├── scraper/
│   ├── __init__.py
│   ├── kubra_client.py    # HTTP-only: discovery chain + tile fetching
│   ├── storage.py         # SQLite writes: schema init, upserts, snapshots
│   └── state.py           # scraper_state table read/write
├── db/
│   ├── __init__.py
│   └── schema.sql         # CREATE TABLE statements (source of truth)
├── run_scraper.py          # Entrypoint: single scrape run (no scheduler yet)
├── .env                    # DB_PATH, LOG_LEVEL, THROTTLE_MS
├── pyproject.toml
└── outages.db              # gitignored
```

Phase 1 does NOT include `scheduler.py` (Phase 2) or `api/` or `web/` (Phase 3).

### SQLite Schema

```sql
-- WAL mode: enabled once at DB init
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;

-- Stable Kubra identity values (SCRP-05)
CREATE TABLE IF NOT EXISTS scraper_state (
    key         TEXT PRIMARY KEY,
    value       TEXT NOT NULL,
    fetched_at  INTEGER NOT NULL   -- epoch seconds
);
-- Keys: instance_id, view_id, deployment_id, last_generation_path, report_uuid_*

-- One row per poll cycle
CREATE TABLE IF NOT EXISTS snapshots (
    id              INTEGER PRIMARY KEY,
    scraped_at      INTEGER NOT NULL,   -- epoch seconds
    generation_path TEXT,               -- interval_generation_data path
    kubra_updated_at INTEGER,           -- Kubra updatedAt epoch millis
    markers_fetched INTEGER DEFAULT 0
);

-- One row per unique outage (identity by fingerprint)
CREATE TABLE IF NOT EXISTS outages (
    fingerprint     TEXT PRIMARY KEY,   -- SHA256 of (start_time, cause, lat_r, lng_r)
    first_seen_snapshot_id INTEGER NOT NULL REFERENCES snapshots(id),
    start_time      TEXT NOT NULL,      -- verbatim from Kubra
    cause           TEXT,               -- verbatim from Kubra
    is_planned      INTEGER NOT NULL DEFAULT 0,  -- 1 if cause LIKE 'SO_%'
    lat             REAL,
    lng             REAL,
    lat_rounded     REAL,               -- ROUND(lat, 4)
    lng_rounded     REAL                -- ROUND(lng, 4)
);

-- Junction: outage appearance per snapshot (append-only)
CREATE TABLE IF NOT EXISTS outage_snapshots (
    snapshot_id     INTEGER NOT NULL REFERENCES snapshots(id),
    fingerprint     TEXT NOT NULL REFERENCES outages(fingerprint),
    cust_affected   INTEGER,
    crew_status     TEXT,               -- verbatim from Kubra
    etr             TEXT,               -- verbatim: ISO timestamp, "ETR-EXP", or NULL
    raw_json        TEXT NOT NULL,      -- full marker JSON blob
    PRIMARY KEY (snapshot_id, fingerprint)
);

-- Operational metrics (feeds Phase 3 freshness indicator)
CREATE TABLE IF NOT EXISTS scraper_metrics (
    id              INTEGER PRIMARY KEY,
    recorded_at     INTEGER NOT NULL,
    poll_count      INTEGER DEFAULT 0,
    error_count     INTEGER DEFAULT 0,
    markers_fetched INTEGER DEFAULT 0,
    duration_ms     INTEGER
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_outage_snapshots_fingerprint ON outage_snapshots(fingerprint);
CREATE INDEX IF NOT EXISTS idx_snapshots_scraped_at ON snapshots(scraped_at);
CREATE INDEX IF NOT EXISTS idx_outages_start_time ON outages(start_time);
```

### Pattern 1: Two httpx Clients (SSL Scoping)

One dedicated client per SSL policy. Never mix.

```python
# Source: httpx SSL docs + project decision
import httpx
import urllib3

# Bootstrap client: verify=False for outages.hydroottawa.com ONLY
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
bootstrap_client = httpx.Client(verify=False, timeout=10.0)

# Kubra client: verify=True (default) for all kubra.io and S3 requests
kubra_client = httpx.Client(timeout=15.0)
```

### Pattern 2: scraper_state Table for Stable Value Persistence (SCRP-05)

```python
def get_state(conn, key: str) -> str | None:
    row = conn.execute(
        "SELECT value FROM scraper_state WHERE key = ?", (key,)
    ).fetchone()
    return row[0] if row else None

def set_state(conn, key: str, value: str) -> None:
    conn.execute(
        "INSERT OR REPLACE INTO scraper_state (key, value, fetched_at) VALUES (?, ?, ?)",
        (key, value, int(time.time()))
    )
    conn.commit()
```

Keys to persist: `instance_id`, `view_id`, `deployment_id`, `last_generation_path`, plus report UUIDs as `report_uuid_{name}`.

### Pattern 3: Outage Fingerprint

```python
import hashlib

def make_fingerprint(start_time: str, cause: str, lat: float, lng: float) -> str:
    lat_r = round(lat, 4)
    lng_r = round(lng, 4)
    raw = f"{start_time}|{cause}|{lat_r}|{lng_r}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]  # 16 hex chars, collision-safe at this scale
```

### Pattern 4: qkh Tile URL Construction

```python
def tile_url(data_path: str, layer_id: str, quadkey: str) -> str:
    qkh = quadkey[-3:][::-1]  # last 3 chars, reversed
    return f"https://kubra.io/{data_path}/public/{layer_id}/{qkh}/{quadkey}.json"

def fetch_tile(client: httpx.Client, url: str) -> list[dict]:
    resp = client.get(url)
    if resp.status_code == 404:
        return []  # no outages in this tile — not an error
    resp.raise_for_status()
    return resp.json().get("file_data", {}).get("markers", [])
```

### Pattern 5: Throttled Tile Fetching

```python
import time, random

THROTTLE_MIN_MS = 100
THROTTLE_MAX_MS = 500

def fetch_all_tiles(client, data_path, layer_id, quadkeys):
    results = []
    failed_tiles = []
    for qk in quadkeys:
        url = tile_url(data_path, layer_id, qk)
        try:
            markers = fetch_tile(client, url)
            results.extend(markers)
        except Exception as e:
            failed_tiles.append((qk, str(e)))
        delay = random.randint(THROTTLE_MIN_MS, THROTTLE_MAX_MS) / 1000
        time.sleep(delay)
    if failed_tiles:
        # Log summary, not per-tile error
        print(f"WARNING: {len(failed_tiles)} tiles failed: {[t[0] for t in failed_tiles]}")
    return results
```

### Pattern 6: Defensive ETR Parser

```python
from datetime import datetime, timezone

def parse_etr(raw: str | None) -> dict:
    """Always store raw; normalize on read. Return dict for logging only."""
    if raw is None:
        return {"type": "none", "raw": None}
    if raw == "ETR-EXP":
        return {"type": "expired", "raw": raw}
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return {"type": "timestamp", "raw": raw, "parsed": dt}
    except ValueError:
        # Unknown format — store raw verbatim, log warning
        print(f"WARNING: unknown ETR format: {raw!r}")
        return {"type": "unknown", "raw": raw}
```

Note: The ETR value stored in SQLite is ALWAYS the raw string. This parser is for logging/validation only during the scrape run.

### Anti-Patterns to Avoid

- **Bootstrap with cached fallback:** If HTML scraping fails, HALT. Do not fall back to cached instanceId/viewId.
- **Global verify=False:** Never set `verify=False` on the kubra_client. SSL bypass is bootstrap-only.
- **In-memory generation path:** The `last_generation_path` must survive restarts — write to `scraper_state` table immediately after fetching.
- **Normalize ETR at write time:** Store ETR verbatim. Parse only for validation/logging.
- **Log 404s as errors:** A tile 404 is an empty result, not a failure.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Quadkey to tile coordinate conversion | Custom bit-shift math | `mercantile` | Bing quadkey spec has edge cases; mercantile is battle-tested |
| Bounding box → tile list | Manual lat/lng division | `mercantile.tiles(west, south, east, north, zooms=N)` | Handles antimeridian, zoom semantics correctly |
| HTTP retry with backoff | Custom retry loop | `httpx` + manual retry (2-3 attempts, see below) | Simple enough to hand-write; no need for `tenacity` at this scale |
| SQLite connection pool | Custom pool | stdlib `sqlite3` with WAL mode | SQLite is single-writer; pooling adds no value |

**Simple retry pattern (no library needed):**
```python
def fetch_with_retry(client, url, max_attempts=3, base_delay=1.0):
    for attempt in range(max_attempts):
        try:
            resp = client.get(url)
            resp.raise_for_status()
            return resp
        except httpx.HTTPError as e:
            if attempt == max_attempts - 1:
                raise
            delay = base_delay * (2 ** attempt)  # exponential: 1s, 2s, 4s
            time.sleep(delay)
```

---

## Common Pitfalls

### Pitfall 1: In-Memory Generation Path Lost on Restart

**What goes wrong:** Scraper tracks `last_generation_path` in a Python variable. On restart, it's gone. Next run re-fetches all tiles and inserts duplicate snapshot rows.

**How to avoid:** Write `last_generation_path` to `scraper_state` table immediately after reading currentState. On startup, read from DB before the first tile fetch.

**Warning signs:** Duplicate snapshot rows with identical `generation_path` but different `scraped_at`.

### Pitfall 2: verify=False Applied to Wrong Client

**What goes wrong:** A single httpx Client is used for both the bootstrap HTML fetch and all kubra.io API calls. `verify=False` suppresses SSL errors across all requests.

**How to avoid:** Two separate client instances — `bootstrap_client` (verify=False) and `kubra_client` (verify=True default). Never pass the bootstrap client to any kubra.io function.

**Warning signs:** No SSL warnings at startup despite known cert issue on hydroottawa.com.

### Pitfall 3: Bootstrap Failure Allows Stale IDs

**What goes wrong:** Bootstrap HTML scraping fails (site down, format changed). Scraper falls back to cached instanceId/viewId. Data appears to scrape successfully but may be pulling from a stale or wrong deployment.

**How to avoid:** If `get_instance_ids_from_html()` raises or returns None, HALT the scraper with a clear error. Never call `get_state(conn, 'instance_id')` as a fallback.

**Warning signs:** Scraper runs "successfully" during a Hydro Ottawa website outage.

### Pitfall 4: Tile 404 Treated as Error

**What goes wrong:** `resp.raise_for_status()` is called before checking for 404. During quiet periods (few or no outages), most tiles return 404, generating log noise and potentially triggering circuit-breaker logic.

**How to avoid:** Check `if resp.status_code == 404: return []` BEFORE calling `raise_for_status()`.

### Pitfall 5: Fingerprint Collision from Lat/Lng Rounding

**What goes wrong:** Two distinct outages have locations that round to the same 4-decimal-place value AND have the same start_time and cause. They map to the same fingerprint.

**How to avoid:** 4 decimal places at Ottawa's latitude (~45°N) gives ~7.8m east-west precision. Collision is theoretically possible but extremely unlikely for distinct physical events. Accept this tradeoff — the alternative (no rounding) creates false duplicates from minor GPS drift in the same outage. Document the known limitation.

### Pitfall 6: scraper_metrics Not Updated on Error

**What goes wrong:** `scraper_metrics` only gets a row when a scrape succeeds. Error cycles are invisible. Phase 3's freshness indicator cannot distinguish "nothing happened" from "everything is failing."

**How to avoid:** Write a `scraper_metrics` row on EVERY poll attempt — success or failure — with `error_count=1` on failure and `markers_fetched=0`.

---

## Code Examples

### DB Initialization

```python
# Source: SQLite WAL docs + project decision
import sqlite3

def init_db(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA foreign_keys=ON")
    # Run schema.sql
    with open("db/schema.sql") as f:
        conn.executescript(f.read())
    return conn
```

### Full Tile URL from Quadkey

```python
# Source: verified from fgregg/kubra source (qkh = quadkey[-3:][::-1])
def build_tile_url(data_path: str, layer_id: str, quadkey: str) -> str:
    qkh = quadkey[-3:][::-1]
    return f"https://kubra.io/{data_path}/public/{layer_id}/{qkh}/{quadkey}.json"
```

### Ottawa Bounding Box to Quadkeys

```python
# Source: mercantile docs
import mercantile

OTTAWA_BBOX = (-76.4, 45.1, -75.0, 45.7)  # west, south, east, north
TILE_ZOOM = 8  # ~4-9 tiles; raises to 14 max for cluster drill-down

def get_ottawa_quadkeys(zoom: int = TILE_ZOOM) -> list[str]:
    tiles = list(mercantile.tiles(*OTTAWA_BBOX, zooms=zoom))
    return [mercantile.quadkey(t) for t in tiles]
```

### currentState Change Detection

```python
def should_fetch_tiles(conn, new_generation_path: str) -> bool:
    cached = get_state(conn, "last_generation_path")
    return cached != new_generation_path

# After successful tile fetch:
set_state(conn, "last_generation_path", new_generation_path)
```

---

## State of the Art

| Old Approach | Current Approach | Impact |
|--------------|------------------|--------|
| requests + BeautifulSoup | httpx (no BS4 needed — API is JSON) | Simpler stack; BS4 not needed for JSON APIs |
| APScheduler (Phase 2 scope) | Not in Phase 1 — single-run `run_scraper.py` | Phase 1 is a manual-run scraper only |
| ORM (SQLAlchemy) | stdlib sqlite3 | Explicitly rejected by project decision |

**Not applicable yet:**
- APScheduler (Phase 2)
- Flask/Chart.js (Phase 3)

---

## Open Questions

1. **Exact Kubra tile marker JSON field names**
   - What we know: Fields include start_time, cause, crew_status, cust_a, etr, lat/lng — documented in PROJECT.md
   - What's unclear: Exact JSON key names (snake_case? camelCase?), nested structure
   - Recommendation: First task in Phase 1 must be a live endpoint probe — fetch one tile with real data and log the raw JSON to confirm field names before writing the parser

2. **Bootstrap HTML structure for instanceId/viewId extraction**
   - What we know: Available in the network tab as request GUIDs; fgregg/kubra obtains them from the HTML page
   - What's unclear: Whether they're embedded in a `<script>` tag, a JSON config block, or must be extracted from a JS bundle
   - Recommendation: Manual inspection of `https://outages.hydroottawa.com` source before implementation; use regex or basic string matching rather than a full HTML parser since the target is a specific JSON-like config block

3. **Cluster vs individual marker threshold in tile JSON**
   - What we know: fgregg/kubra recursively descends when clusters are detected, up to zoom 14
   - What's unclear: What field in the tile JSON indicates "this is a cluster, not an individual marker"?
   - Recommendation: Examine live tile response at zoom 8; the cluster field is likely `n` (count > 1) or a `type: "cluster"` flag — verify empirically before coding the drill-down logic

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 8.x |
| Config file | `pyproject.toml` `[tool.pytest.ini_options]` — Wave 0 |
| Quick run command | `uv run pytest tests/ -x -q` |
| Full suite command | `uv run pytest tests/ -v` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| SCRP-01 | instanceId/viewId extracted from mocked HTML | unit | `uv run pytest tests/test_kubra_client.py::test_bootstrap_parse -x` | Wave 0 |
| SCRP-02 | currentState response parsed for deploymentId + generation_path | unit | `uv run pytest tests/test_kubra_client.py::test_current_state_parse -x` | Wave 0 |
| SCRP-03 | Configuration response parsed for report UUIDs | unit | `uv run pytest tests/test_kubra_client.py::test_config_parse -x` | Wave 0 |
| SCRP-04 | Tile URL constructed correctly with qkh transform | unit | `uv run pytest tests/test_kubra_client.py::test_tile_url_qkh -x` | Wave 0 |
| SCRP-04 | Tile fetch returns markers list; 404 returns empty list | unit | `uv run pytest tests/test_kubra_client.py::test_tile_404_returns_empty -x` | Wave 0 |
| SCRP-05 | scraper_state table persists and retrieves keys | unit | `uv run pytest tests/test_storage.py::test_state_persistence -x` | Wave 0 |
| SCRP-05 | Scraper resumes from last_generation_path after restart | integration | `uv run pytest tests/test_storage.py::test_state_survives_restart -x` | Wave 0 |
| SCRP-10 | bootstrap_client uses verify=False; kubra_client uses verify=True | unit | `uv run pytest tests/test_kubra_client.py::test_ssl_client_scoping -x` | Wave 0 |
| SCRP-11 | Raw Kubra fields stored verbatim in outage_snapshots | unit | `uv run pytest tests/test_storage.py::test_raw_verbatim_storage -x` | Wave 0 |
| SCRP-11 | ETR "ETR-EXP", null, ISO string, unknown all stored without exception | unit | `uv run pytest tests/test_storage.py::test_etr_variants -x` | Wave 0 |

### Sampling Rate

- **Per task commit:** `uv run pytest tests/ -x -q`
- **Per wave merge:** `uv run pytest tests/ -v`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps

- [ ] `tests/__init__.py` — empty package marker
- [ ] `tests/test_kubra_client.py` — covers SCRP-01 through SCRP-04, SCRP-10
- [ ] `tests/test_storage.py` — covers SCRP-05, SCRP-11
- [ ] `tests/conftest.py` — shared fixtures (in-memory SQLite, sample tile JSON, mock HTML)
- [ ] Framework install: `uv add --dev pytest pytest-httpx` — if pyproject.toml does not exist yet

---

## Sources

### Primary (HIGH confidence)

- [fgregg/kubra GitHub](https://github.com/fgregg/kubra) — qkh URL transform (`quadkey[-3:][::-1]`) verified from source; URL patterns verified
- [httpx SSL docs](https://www.python-httpx.org/advanced/ssl/) — two-client pattern for scoped verify=False
- [mercantile PyPI/docs](https://mercantile.readthedocs.io/) — `tiles()`, `quadkey()` functions confirmed
- `.planning/research/STACK.md` — full stack decisions (HIGH, pre-researched 2026-03-11)
- `.planning/research/ARCHITECTURE.md` — snapshot schema, WAL pattern (HIGH, pre-researched 2026-03-11)
- `.planning/research/PITFALLS.md` — Kubra-specific pitfalls (MEDIUM, pre-researched 2026-03-11)

### Secondary (MEDIUM confidence)

- [openkentuckiana/power-outage-data kubra_scraper.py](https://github.com/codeforkyana/power-outage-data/blob/master/kubra_scraper.py) — confirms max zoom 14, recursive descend pattern, quadkey approach
- WebSearch results confirming mercantile library usage pattern for bounding box → quadkey conversion

### Tertiary (LOW confidence)

- Ottawa bounding box coordinates — approximate; exact service territory boundary not verified. The bounding box (-76.4, 45.1, -75.0, 45.7) covers greater Ottawa area but may include tiles outside service area. Effect: a few extra 404 responses, zero data loss.

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — locked by project decision, verified from existing research
- Kubra API chain: HIGH — URL patterns verified from fgregg/kubra source
- qkh quadkey transform: HIGH — verified from fgregg/kubra source code (`quadkey[-3:][::-1]`)
- SQLite schema: HIGH — snapshot pattern from prior architecture research
- Tile field names: LOW — exact JSON keys require live endpoint verification
- Bootstrap HTML structure: LOW — requires manual inspection before implementation

**Research date:** 2026-03-11
**Valid until:** 2026-04-11 (Kubra API patterns are stable; bootstrap HTML structure could change)
