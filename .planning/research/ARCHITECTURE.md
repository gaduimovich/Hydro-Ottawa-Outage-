# Architecture Research

**Domain:** Polling scraper + SQLite historical store + Python web dashboard
**Researched:** 2026-03-11
**Confidence:** HIGH

## Standard Architecture

### System Overview

```
┌─────────────────────────────────────────────────────────────┐
│                     Scraper Process                          │
├─────────────────────────────────────────────────────────────┤
│  ┌──────────────┐   ┌──────────────┐   ┌────────────────┐  │
│  │   Scheduler  │ → │ Kubra Client │ → │  State Tracker │  │
│  │ (15-min poll)│   │ (HTTP fetch) │   │  (diff/upsert) │  │
│  └──────────────┘   └──────────────┘   └───────┬────────┘  │
└──────────────────────────────────────────────────┼──────────┘
                                                   │ write
┌──────────────────────────────────────────────────┼──────────┐
│                    Storage Layer                  │          │
├───────────────────────────────────────────────────┼──────────┤
│  ┌────────────────────────────────────────────────┴──────┐  │
│  │               SQLite Database (outages.db)            │  │
│  │  outages │ snapshots │ outage_snapshots │ config_cache │  │
│  └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                                                   │ read
┌──────────────────────────────────────────────────┼──────────┐
│                   Web Dashboard Process           │          │
├───────────────────────────────────────────────────┼──────────┤
│  ┌──────────────┐   ┌──────────────┐   ┌──────────┴──────┐  │
│  │  FastAPI app │ ← │  API routes  │ ← │  Query layer    │  │
│  │  + Uvicorn   │   │  /api/...    │   │  (SQLAlchemy)   │  │
│  └──────┬───────┘   └──────────────┘   └─────────────────┘  │
│         │ serve                                              │
│  ┌──────┴───────┐                                           │
│  │ Static assets│                                           │
│  │ (JS charts,  │                                           │
│  │  HTML pages) │                                           │
│  └──────────────┘                                           │
└─────────────────────────────────────────────────────────────┘
```

### Component Responsibilities

| Component | Responsibility | Typical Implementation |
|-----------|----------------|------------------------|
| Scheduler | Fires poll every 15 min; manages next-run timing | APScheduler `BackgroundScheduler` or `AsyncIOScheduler` |
| Kubra Client | Executes the Kubra discovery chain; fetches cluster tiles; handles SSL `verify=False` | `requests` with a session; retry on transient errors |
| State Tracker | Compares current snapshot to previous; detects new/updated/resolved outages; writes to DB | Python diffing against last snapshot's outage IDs |
| SQLite Database | Persists all outage events, snapshots, and stable config cache | sqlite3 / SQLAlchemy Core or ORM |
| FastAPI app | Serves REST API endpoints consumed by the frontend | FastAPI + Uvicorn |
| Query layer | Aggregates historical data for charts, rankings, timeline | SQLAlchemy queries; can be raw SQL for complex aggregations |
| Static assets | Chart UI, timeline pages | Lightweight JS (Chart.js or similar); no build pipeline needed for MVP |

## Recommended Project Structure

```
hydroOttawa/
├── scraper/
│   ├── __init__.py
│   ├── scheduler.py       # APScheduler setup and poll loop
│   ├── kubra_client.py    # All Kubra HTTP calls (discovery chain + tiles)
│   ├── state_tracker.py   # Diff logic: new / updated / resolved outages
│   └── config_cache.py    # Persists instanceId, viewId, report UUIDs to DB
├── db/
│   ├── __init__.py
│   ├── connection.py      # SQLAlchemy engine, session factory
│   ├── models.py          # ORM table definitions
│   └── migrations/        # Schema migration scripts (plain SQL or Alembic)
├── api/
│   ├── __init__.py
│   ├── main.py            # FastAPI app factory, lifespan hook
│   └── routes/
│       ├── outages.py     # /api/outages — timeline, detail
│       ├── stats.py       # /api/stats — trends, customer impact
│       └── areas.py       # /api/areas — ward/neighbourhood rankings
├── web/
│   ├── index.html         # Dashboard entry point
│   ├── timeline.html      # Searchable outage timeline
│   └── static/
│       ├── app.js         # Chart rendering, fetch calls
│       └── style.css
├── run_scraper.py         # Entrypoint: starts scheduler standalone
├── run_api.py             # Entrypoint: starts FastAPI + Uvicorn
├── outages.db             # SQLite database file (gitignored)
└── requirements.txt
```

### Structure Rationale

- **scraper/:** Isolated from web layer — can run independently as a cron job or daemon without importing FastAPI.
- **db/:** Shared between scraper and API. Both import from here; no duplication of model definitions.
- **api/:** Pure read layer for the dashboard. No writes happen here — only the scraper writes to SQLite.
- **web/:** Minimal static HTML/JS. No frontend build pipeline needed for MVP. Served by FastAPI's `StaticFiles`.
- **run_scraper.py / run_api.py:** Two separate entry points allow running as two processes (recommended) or a single combined process during development.

## Architectural Patterns

### Pattern 1: Snapshot + Junction Table (Lifecycle Tracking)

**What:** Three-table schema — `outages`, `snapshots`, `outage_snapshots` — where presence/absence in a snapshot implicitly encodes the outage lifecycle.
**When to use:** Any time you poll a live feed and want to reconstruct "first seen" / "last seen" / "resolved" without explicit status flags.
**Trade-offs:** Simple to write to (append-only inserts), slightly complex to query for resolved time (need MAX(snapshot_id) where outage last appeared).

This pattern was validated at production scale by Simon Willison's PG&E outage tracker (same domain: polling a power utility's Kubra-based outage map).

```python
# Resolving an outage = it simply stops appearing in new snapshots.
# "First seen" = MIN(snapshot.scraped_at) for outage_id
# "Resolved at" = MAX(snapshot.scraped_at) for outage_id (if not in latest snapshot)
```

Schema sketch:

```sql
CREATE TABLE snapshots (
    id          INTEGER PRIMARY KEY,
    scraped_at  INTEGER NOT NULL,        -- epoch millis
    generation  TEXT,                    -- Kubra interval_generation_data path
    updated_at  INTEGER                  -- Kubra updatedAt epoch millis
);

CREATE TABLE outages (
    outage_id   TEXT PRIMARY KEY,        -- Kubra marker identifier
    cause       TEXT,
    is_planned  INTEGER NOT NULL DEFAULT 0,  -- 1 if cause starts with SO_
    lat         REAL,
    lng         REAL
);

CREATE TABLE outage_snapshots (
    snapshot_id     INTEGER NOT NULL REFERENCES snapshots(id),
    outage_id       TEXT NOT NULL REFERENCES outages(outage_id),
    cust_affected   INTEGER,
    crew_status     TEXT,
    etr             TEXT,               -- raw value: ISO timestamp, "ETR-EXP", or NULL
    PRIMARY KEY (snapshot_id, outage_id)
);
```

### Pattern 2: Config Cache Table (Stable Value Persistence)

**What:** Store Kubra discovery-chain values (instanceId, viewId, deploymentId, report UUIDs) in a SQLite table with a `fetched_at` timestamp. Re-use until stale or until a 404 forces re-discovery.
**When to use:** When upstream discovery calls are expensive or rate-limited and values rarely change.
**Trade-offs:** Adds a read on every poll start, but eliminates redundant HTTP calls. Simpler than a file-based cache.

```python
# On poll start:
# 1. Read config_cache table — if fresh, use cached values
# 2. If stale or missing, run full discovery chain, write to cache
# 3. Proceed with data fetch using cached values
```

### Pattern 3: Scraper and API as Separate Processes

**What:** `run_scraper.py` runs the APScheduler loop; `run_api.py` runs FastAPI. Both open SQLite with WAL mode enabled.
**When to use:** Always for this project — prevents APScheduler duplicate-job issues that arise when Uvicorn spawns multiple workers.
**Trade-offs:** Two processes to manage locally (minor inconvenience); cleaner isolation; both can be restarted independently.

```python
# SQLite WAL mode allows one writer + multiple concurrent readers
# Enable at connection time:
engine = create_engine("sqlite:///outages.db",
                       connect_args={"check_same_thread": False})
with engine.connect() as conn:
    conn.execute(text("PRAGMA journal_mode=WAL"))
```

## Data Flow

### Scrape Flow (every 15 minutes)

```
Scheduler fires
    ↓
kubra_client.get_current_state()   -- check generation path
    ↓ (skip if generation unchanged)
kubra_client.fetch_all_tiles()     -- quadkey tile JSON files
    ↓
state_tracker.process(markers)     -- diff against previous snapshot
    ↓
db.write_snapshot(snapshot)        -- INSERT snapshots row
db.upsert_outages(new_outages)     -- INSERT OR IGNORE outages rows
db.write_outage_snapshots(links)   -- INSERT outage_snapshots rows
```

### Dashboard Request Flow

```
Browser requests /api/stats/trends
    ↓
FastAPI route handler
    ↓
Query layer (SQLAlchemy)
    ↓ read (WAL-safe concurrent read)
SQLite → aggregate rows
    ↓
JSON response → Chart.js renders chart
```

### Key Data Flows

1. **Generation skip:** If `currentState` returns the same `interval_generation_data` path as last poll, no tile fetches occur — only a lightweight HEAD request was made.
2. **Outage resolution:** No explicit "close" event. An outage is considered resolved when it no longer appears in `outage_snapshots` for the latest `snapshot_id`. API queries derive resolved time from `MAX(scraped_at)` of the last snapshot containing the outage.
3. **ETR normalization:** Raw ETR values (ISO timestamp / `"ETR-EXP"` / null) are stored verbatim in `outage_snapshots.etr`. The API layer normalizes on read — keeps schema simple and raw data intact.

## Scaling Considerations

| Scale | Architecture Adjustments |
|-------|--------------------------|
| Local / 1-2 users | Single SQLite file, two processes (scraper + API), WAL mode. No changes needed. |
| Small VPS / 10-50 users | Same architecture. Add nginx in front of Uvicorn. SQLite handles concurrent reads fine. |
| Cloud / 100+ users or write pressure | Migrate SQLite to PostgreSQL; keep scraper process unchanged (swap SQLAlchemy engine URL only). Deploy scraper as systemd service or container. |

### Scaling Priorities

1. **First bottleneck:** SQLite write contention if scraper and API ever attempt simultaneous writes. Prevented by WAL mode + write-only scraper / read-only API separation.
2. **Second bottleneck:** Query performance on large `outage_snapshots` table. Add indexes on `(outage_id)` and `(snapshot_id)` from day one.

## Anti-Patterns

### Anti-Pattern 1: Running Scheduler Inside the API Process

**What people do:** Start APScheduler inside the FastAPI `lifespan` alongside Uvicorn with multiple workers.
**Why it's wrong:** Each Uvicorn worker spawns its own APScheduler instance, causing the poll to run N times per cycle and writing duplicate snapshot rows.
**Do this instead:** Keep `run_scraper.py` as a completely separate process. The API process is read-only.

### Anti-Pattern 2: Storing Only the Latest State

**What people do:** Upsert outage rows on each poll, overwriting previous values in-place.
**Why it's wrong:** Loses all history of how an outage evolved (crew status changes, ETR updates, customer count changes). Defeats the core value of the system.
**Do this instead:** Append-only `outage_snapshots` rows per poll cycle. Every poll adds a new junction row — nothing is overwritten.

### Anti-Pattern 3: Normalizing ETR at Write Time

**What people do:** Parse and normalize the ETR field (ISO → datetime, "ETR-EXP" → sentinel value) when inserting into SQLite.
**Why it's wrong:** Hydro Ottawa/Kubra ETR formats can change. If the normalization logic is wrong, raw data is destroyed.
**Do this instead:** Store ETR verbatim as text. Normalize in the API query layer or in a computed column. Raw data stays intact.

### Anti-Pattern 4: Fetching All Tiles on Every Poll

**What people do:** Fetch all quadkey tiles every cycle regardless of whether upstream data changed.
**Why it's wrong:** Unnecessary HTTP load; wastes bandwidth; risks rate limiting.
**Do this instead:** Check `currentState.interval_generation_data` first. Only fetch tiles when the generation path has changed since last poll.

## Integration Points

### External Services

| Service | Integration Pattern | Notes |
|---------|---------------------|-------|
| outages.hydroottawa.com | HTTP GET, `requests` session, `verify=False` | SSL cert verification fails — must suppress; log warning |
| kubra.io API | HTTP GET, anonymous, no auth | Discovery chain: HTML → bootstrap config → currentState → configuration |
| S3 data bucket (kubra) | HTTP GET to pre-signed or public S3 URLs | Tile JSON files; 404 = no outages in that tile, not an error |

### Internal Boundaries

| Boundary | Communication | Notes |
|----------|---------------|-------|
| scraper/ ↔ db/ | Direct function calls (same process) | scraper imports db models and writes |
| api/ ↔ db/ | Direct function calls (same process) | API imports db models and reads |
| scraper process ↔ api process | SQLite file (WAL mode) | No IPC needed — SQLite is the shared state |
| api/ ↔ web/ | HTTP JSON (REST) | Browser fetches /api/... endpoints; no SSR |

## Build Order Implications

The component dependency graph drives a natural build order:

1. **db/ (models + schema)** — everything else depends on having a stable schema. Build and migrate first.
2. **scraper/kubra_client** — pure HTTP fetching, no DB dependency. Can be built and tested in isolation.
3. **scraper/state_tracker + scheduler** — requires db/ and kubra_client. Completes the data pipeline.
4. **api/routes** — requires db/ with data in it. Build after a few scrape cycles have populated SQLite.
5. **web/ (dashboard UI)** — requires API routes. Build last; iterate on charts once real data is available.

## Sources

- Simon Willison, "Tracking PG&E outages" (same domain — Kubra-based utility outage scraper): https://simonwillison.net/2019/Oct/10/pge-outages/
- APScheduler documentation (scheduler types, FastAPI integration): https://apscheduler.readthedocs.io/en/3.x/userguide.html
- FastAPI SQL Databases guide (SQLAlchemy + SQLite patterns): https://fastapi.tiangolo.com/tutorial/sql-databases/
- "Implementing Background Job Scheduling in FastAPI with APScheduler": https://rajansahu713.medium.com/implementing-background-job-scheduling-in-fastapi-with-apscheduler-6f5fdabf3186
- SQLModel (SQLAlchemy + Pydantic combined, FastAPI-native): https://github.com/fastapi/sqlmodel

---
*Architecture research for: polling scraper + SQLite + web dashboard (Hydro Ottawa outage tracker)*
*Researched: 2026-03-11*
