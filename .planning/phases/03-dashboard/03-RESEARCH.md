# Phase 03: Dashboard - Research

**Researched:** 2026-03-11
**Domain:** Flask web dashboard — Jinja2 templates, REST JSON API, Tailwind CSS CDN, Leaflet.js, SQLite query patterns
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**Timeline Layout**
- Vertical timeline with chronological outage nodes
- Rich preview per node: date/time, cause, customers affected, duration, crew status, ETR, location, planned/unplanned badge
- Color-coded nodes: different color for planned vs unplanned outages
- Paginated: 20-50 outages per page with prev/next navigation

**Filtering & Date Range**
- Inline filter bar above the timeline with preset buttons (7d, 30d, 90d, 1y) and custom date picker
- Instant apply — clicking a preset or selecting dates immediately reloads the timeline
- Filter state persists in URL query params (e.g., /dashboard?range=7d or ?from=...&to=...)
- Default range: 7 days on first load

**Outage Detail View**
- Side panel (slide-out on the right) when clicking a timeline entry — timeline stays visible
- Show just the latest ETR value, not ETR history across snapshots
- Mini map using Leaflet/OpenStreetMap showing the outage location pin
- Human-readable duration ("2h 15m", "Ongoing" if not resolved) — no raw timestamps

**Freshness Indicator**
- Badge in the header bar: "Last scraped: X min ago" — visible on every page
- Stale threshold: 1 hour — badge color changes from green to yellow/red
- Auto-refresh: polls freshness endpoint every 60s to update badge without page reload

**Overall Page Layout**
- Top navigation bar with app title ("Hydro Ottawa Tracker"), freshness badge, room for future pages
- Respects OS light/dark preference (system theme via CSS prefers-color-scheme)
- Styled with Tailwind CSS from CDN — no build step
- Flask + Jinja2 templates serving HTML with Chart.js from CDN for any future charts

**Empty & Error States**
- No outages in range: message "No outages found" with quick links to try wider ranges (30d, 90d, All)
- Empty database (fresh install): same empty message — no special first-run experience
- Database connection error: dashboard chrome loads (header, nav) but timeline area shows inline error message

### Claude's Discretion
- Exact color palette for planned/unplanned and light/dark themes
- Page size within 20-50 range
- Leaflet map zoom level and tile provider
- Timeline node visual design (shape, spacing, connectors)
- Exact Tailwind classes and component structure
- How custom date picker is implemented (native input vs library)
- API endpoint structure (REST routes for timeline, detail, freshness)
- Responsive behavior on mobile (not discussed — use best judgment)

### Deferred Ideas (OUT OF SCOPE)
None — discussion stayed within phase scope
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| DASH-01 | User can view a chronological timeline of past outages | SQLite ORDER BY scraped_at DESC + LIMIT/OFFSET pagination; Flask route renders Jinja2 template |
| DASH-02 | User can filter outages by date range (presets: 7d, 30d, 90d, 1y, custom) | URL query params `range`/`from`/`to`; epoch arithmetic in SQLite WHERE clause; JS preset buttons update URL and reload |
| DASH-03 | User can view outage detail: cause, crew status, ETR, duration, location, customers affected | Side-panel driven by JS fetch of `/api/outage/<fingerprint>`; latest snapshot via MAX(snapshot_id); Leaflet pin for lat/lng |
| DASH-04 | User can see data freshness indicator (last successful scrape timestamp) | `scraper_metrics` table MAX(recorded_at) WHERE error_count=0; `/api/freshness` endpoint; JS polls every 60s |
| DASH-05 | User can distinguish planned vs unplanned outages in the timeline | `outages.is_planned` column already set; CSS class / badge driven by this flag |
</phase_requirements>

---

## Summary

The dashboard is a Flask + Jinja2 server-rendered single-page-style application. The main page renders a Jinja2 template that includes Tailwind CSS (CDN script tag) and Leaflet (CDN script tag), then fetches dynamic timeline and detail data from lightweight JSON API endpoints on the same Flask server. This hybrid approach avoids a frontend build step while keeping interactivity (side panel, auto-refresh badge, filter bar) clean and maintainable with vanilla JavaScript.

The data layer is the existing `outages.db` SQLite file with WAL mode already configured. Flask reads from it with a per-request connection using `flask.g`, `sqlite3.Row`, and `jsonify([dict(r) for r in rows])`. The scraper writes to the same file concurrently without locking issues due to WAL mode.

The key complexity areas are: (1) composing the correct SQL join across `outages`, `outage_snapshots`, and `snapshots` to get the latest snapshot state per outage, (2) epoch-to-human-duration conversion in Python, and (3) keeping Leaflet map lifecycle correct inside the slide-out panel (must call `map.invalidateSize()` after the panel becomes visible).

**Primary recommendation:** Serve a single Jinja2 template from `GET /dashboard`, expose three JSON endpoints (`/api/timeline`, `/api/outage/<fingerprint>`, `/api/freshness`), and drive the UI entirely with vanilla JS — no frontend framework needed.

---

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| Flask | 3.1.x | HTTP server, routing, Jinja2 rendering | Already decided; stdlib-friendly; no ORM needed |
| Jinja2 | (bundled with Flask) | Server-side HTML templating | Comes with Flask; no separate install |
| Tailwind CSS | CDN `https://cdn.tailwindcss.com` (v3) | Utility-first styling, no build step | Explicitly decided in CONTEXT.md |
| Leaflet.js | 1.9.4 via unpkg CDN | Interactive mini map for outage location | Explicitly decided; stable production release |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| sqlite3 | stdlib | DB queries from Flask | Already used by scraper; WAL enables concurrent reads |
| pytest | >=8.0 (already installed) | Unit + integration tests | All tests |
| pytest-httpx | >=0.35 (already installed) | Mock HTTP clients | Not needed here — no outbound HTTP |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Tailwind CDN | Bootstrap CDN | Tailwind locked; Bootstrap not in scope |
| Leaflet 1.9.4 | Leaflet 2.0-alpha | 2.0-alpha is experimental; 1.9.4 is stable production |
| Vanilla JS | Alpine.js / htmx | No extra library needed for this scope; vanilla keeps zero-dependency constraint |
| Native `<input type="date">` | Flatpickr / Pikaday | Native date input is sufficient; Claude's discretion |

**Installation:**
```bash
uv add flask
# Tailwind and Leaflet are CDN-only — no pip/npm install
```

---

## Architecture Patterns

### Recommended Project Structure
```
dashboard/
├── __init__.py          # Flask app factory: create_app(db_path)
├── routes.py            # Blueprint: GET /dashboard, /api/timeline, /api/outage/<fp>, /api/freshness
├── queries.py           # SQL helpers: get_timeline_page(), get_outage_detail(), get_freshness()
└── templates/
    └── dashboard/
        └── index.html   # Single Jinja2 template for the dashboard page
run_api.py               # Entry point: create_app() + app.run()
tests/
└── test_dashboard.py    # Flask test client tests for all routes
```

### Pattern 1: Flask App Factory with Blueprint
**What:** `create_app(db_path)` constructs the Flask app, registers the dashboard blueprint, and wires the DB path into app config.
**When to use:** All Flask apps with more than one file. Enables test isolation (each test gets its own app instance with a tmp DB path).
**Example:**
```python
# dashboard/__init__.py
# Source: https://flask.palletsprojects.com/en/stable/blueprints/
from flask import Flask
from .routes import dashboard_bp

def create_app(db_path: str) -> Flask:
    app = Flask(__name__)
    app.config["DATABASE"] = db_path
    app.register_blueprint(dashboard_bp)
    return app
```

### Pattern 2: Per-Request SQLite Connection via `flask.g`
**What:** `get_db()` opens one connection per request, stored on `g`, closed via `teardown_appcontext`.
**When to use:** All DB access inside Flask routes and query helpers.
**Example:**
```python
# dashboard/queries.py
# Source: https://flask.palletsprojects.com/en/stable/patterns/sqlite3/
import sqlite3
from flask import g, current_app

def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(
            current_app.config["DATABASE"],
            check_same_thread=False,
        )
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA journal_mode=WAL")
    return g.db
```

### Pattern 3: Timeline SQL Query (Latest Snapshot per Outage)
**What:** JOIN outages → outage_snapshots via MAX(snapshot_id) subquery to get the most recent scraper observation for each outage.
**When to use:** DASH-01, DASH-03 — the timeline list and detail view both need latest-snapshot state.
**Example:**
```sql
-- Source: derived from schema.sql; outage_snapshots PK is (snapshot_id, fingerprint)
SELECT
    o.fingerprint,
    o.start_time,
    o.cause,
    o.is_planned,
    o.lat,
    o.lng,
    o.resolved_at,
    s_first.scraped_at  AS first_seen_at,
    s_last.scraped_at   AS last_seen_at,
    os.cust_affected,
    os.crew_status,
    os.etr_type,
    os.etr_timestamp
FROM outages o
JOIN outage_snapshots os
    ON os.fingerprint = o.fingerprint
    AND os.snapshot_id = (
        SELECT MAX(snapshot_id) FROM outage_snapshots
        WHERE fingerprint = o.fingerprint
    )
JOIN snapshots s_first ON s_first.id = o.first_seen_snapshot_id
JOIN snapshots s_last  ON s_last.id  = o.last_seen_snapshot_id
WHERE s_first.scraped_at >= :from_epoch
  AND s_first.scraped_at <  :to_epoch
ORDER BY s_first.scraped_at DESC
LIMIT :page_size OFFSET :offset
```

### Pattern 4: Freshness Query
**What:** Single MAX query on `scraper_metrics` for the last successful poll (error_count = 0).
**When to use:** DASH-04 — `/api/freshness` endpoint.
**Example:**
```sql
-- Source: derived from schema.sql scraper_metrics table
SELECT MAX(recorded_at) AS last_success_at
FROM scraper_metrics
WHERE error_count = 0
```

### Pattern 5: Duration Formatting in Python
**What:** Convert epoch seconds to human string. Scraper stores `start_time` as verbatim Kubra string and `resolved_at` as epoch seconds.
**When to use:** DASH-03 detail panel duration field.
**Example:**
```python
# Source: project pattern — SCRP-11 normalization-on-read
import time
from datetime import datetime, timezone

def format_duration(first_seen_at: int, resolved_at: int | None) -> str:
    end = resolved_at if resolved_at else int(time.time())
    seconds = max(0, end - first_seen_at)
    if resolved_at is None:
        h, m = divmod(seconds // 60, 60)
        return f"Ongoing ({h}h {m}m so far)" if h else f"Ongoing ({m}m so far)"
    h, m = divmod(seconds // 60, 60)
    if h:
        return f"{h}h {m}m"
    return f"{m}m"
```

### Pattern 6: Tailwind Dark Mode via `prefers-color-scheme`
**What:** `darkMode: 'media'` in inline `tailwind.config` — OS preference is respected automatically with no JS.
**When to use:** The user's decision is system theme only, no manual toggle needed.
**Example:**
```html
<!-- Source: https://tailwindcss.com/docs/dark-mode -->
<script src="https://cdn.tailwindcss.com"></script>
<script>
  tailwind.config = { darkMode: 'media' }
</script>
<!-- Usage: -->
<div class="bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100">
```

### Pattern 7: Leaflet Mini Map in Side Panel
**What:** Initialize Leaflet map only when panel opens. Call `invalidateSize()` after panel becomes visible (panel is hidden initially; Leaflet needs to know real dimensions).
**When to use:** DASH-03 — side panel detail view with location pin.
**Example:**
```javascript
// Source: https://leafletjs.com/ — standard Leaflet initialization
let detailMap = null;

function openDetailPanel(outage) {
    document.getElementById('detail-panel').classList.remove('hidden');
    if (!detailMap) {
        detailMap = L.map('detail-map').setView([outage.lat, outage.lng], 14);
        L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
            maxZoom: 19,
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        }).addTo(detailMap);
    } else {
        detailMap.setView([outage.lat, outage.lng], 14);
    }
    detailMap.invalidateSize();  // CRITICAL: must call after panel becomes visible
    // Clear previous markers
    detailMap.eachLayer(l => { if (l instanceof L.Marker) detailMap.removeLayer(l); });
    L.marker([outage.lat, outage.lng]).addTo(detailMap);
}
```

### Pattern 8: Auto-Refreshing Freshness Badge
**What:** `setInterval` polls `/api/freshness` every 60s and updates badge text and color class.
**When to use:** DASH-04 — badge visible on every page, updating without reload.
**Example:**
```javascript
const STALE_THRESHOLD_S = 3600; // 1 hour

async function updateFreshnessBadge() {
    const res = await fetch('/api/freshness');
    const data = await res.json();
    const badge = document.getElementById('freshness-badge');
    const ageS = Math.floor(Date.now() / 1000) - data.last_success_at;
    const ageMin = Math.floor(ageS / 60);
    badge.textContent = ageMin < 1 ? 'Last scraped: just now' : `Last scraped: ${ageMin}m ago`;
    badge.className = badge.className.replace(/bg-(green|yellow|red)-\d+/g, '');
    badge.classList.add(ageS > STALE_THRESHOLD_S ? 'bg-red-500' : 'bg-green-500');
}
updateFreshnessBadge();
setInterval(updateFreshnessBadge, 60_000);
```

### Anti-Patterns to Avoid
- **Reinitializing Leaflet map on every panel open:** Creates a new map instance each time, leaking memory and breaking resize behavior. Initialize once, reuse with `setView()` + `invalidateSize()`.
- **Storing DB connection on module-level in Flask:** Flask may serve requests from multiple threads. Use `flask.g` for per-request connections.
- **Using SQLite `row_factory = dict` and then forgetting to close cursors:** Use `sqlite3.Row` + `dict(row)` at serialization time; the `query_db` helper pattern handles this cleanly.
- **Using `OFFSET` for large page numbers without an index:** The `idx_outages_start_time` and `idx_snapshots_scraped_at` indexes are already in schema.sql. ORDER BY `scraped_at` with these indexes keeps pagination fast up to thousands of outages.
- **String-formatting SQL with user input:** Always use parameterized queries (`?` placeholders). URL query params like `?from=` must be validated and converted to epoch integers before use.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Interactive map with pin | Custom SVG overlay | Leaflet 1.9.4 + OSM tiles | Tile loading, projection math, zoom, retina display all handled |
| Utility CSS | Custom stylesheet | Tailwind CDN | Dark mode, responsive, spacing system all included |
| ETR parsing | Custom regex | `scraper/etr_parser.py` already exists | `etr_type` and `etr_timestamp` columns already in `outage_snapshots` |
| DB schema/migration | New schema | `scraper/storage.py:init_db()` already handles this | All tables and indexes already exist |
| Date range epoch conversion | Custom JS | Native `<input type="date">` → `.valueAsNumber / 1000` | Browser gives epoch ms; divide by 1000 for SQLite epoch seconds |

**Key insight:** The scraper phase already did the hard normalization work. The dashboard only needs to read columns that were pre-computed at write time (`is_planned`, `etr_type`, `etr_timestamp`, `lat_rounded`, `lng_rounded`).

---

## Common Pitfalls

### Pitfall 1: Leaflet Map Invisible on First Open
**What goes wrong:** Map renders as a grey blank or tiles are misaligned.
**Why it happens:** Leaflet calculates tile layout when the map container has `display: none` or zero dimensions. The container must be visible when `L.map()` is first called, or `invalidateSize()` must be called immediately after showing it.
**How to avoid:** Always call `detailMap.invalidateSize()` after the panel's CSS transition completes (or after removing `hidden` class). See Pattern 7 above.
**Warning signs:** Grey tiles, wrong zoom, markers in wrong position.

### Pitfall 2: SQLite WAL Reader Sees Stale Data
**What goes wrong:** Timeline shows data that's several polls behind reality.
**Why it happens:** Flask reads from the same WAL file but the reader connection may cache the read snapshot. WAL readers see the DB state at the time their transaction started.
**How to avoid:** The per-request `get_db()` opens a fresh connection each request — this is correct. Do NOT open a single connection at module startup and reuse it across requests.
**Warning signs:** Freshness badge shows "just now" but timeline doesn't include the latest outages.

### Pitfall 3: URL Query Param Injection into SQL
**What goes wrong:** `?from=1 OR 1=1` type attacks if params are not validated.
**Why it happens:** Treating URL params as trusted integers without validation.
**How to avoid:** Explicitly `int()` cast query params and use parameterized queries (`?`). Return 400 if conversion fails.
**Warning signs:** Any SQL query that uses `f"... {request.args.get('from')}"`.

### Pitfall 4: Tailwind CDN Flash of Unstyled Content (FOUC)
**What goes wrong:** Page briefly shows unstyled HTML before Tailwind applies classes.
**Why it happens:** Tailwind CDN uses a MutationObserver that fires after initial render.
**How to avoid:** Put `<script src="https://cdn.tailwindcss.com"></script>` as a **blocking script** (no `defer`, no `async`) in `<head>`. CONTEXT.md already specifies CDN — accept this as a known limitation of the no-build-step approach.
**Warning signs:** Visible layout jump on page load.

### Pitfall 5: Epoch Timezone Confusion
**What goes wrong:** Date range filters silently off by hours or days.
**Why it happens:** SQLite stores epochs as UTC integers. JavaScript `Date` and native `<input type="date">` operate in the user's local timezone. A "last 7 days" filter that converts via `new Date()` midnight in local time will differ from UTC midnight.
**How to avoid:** Compute epoch ranges server-side in Python using `datetime.now(timezone.utc)` arithmetic. Client sends only the preset name (`range=7d`) or ISO date strings (`from=2026-03-01`); server converts to UTC epoch integers.
**Warning signs:** Filter shows wrong outages near day boundaries.

### Pitfall 6: Page Count Query is Slow Without COUNT(*)
**What goes wrong:** Pagination "total pages" calculation times out on large datasets.
**Why it happens:** Running a second `SELECT COUNT(*)` with the same JOIN and WHERE clause for each page request.
**How to avoid:** Use `SELECT COUNT(*) FROM outages WHERE first_seen_snapshot_id IN (SELECT id FROM snapshots WHERE scraped_at BETWEEN ? AND ?)` — simpler than the full join. Or accept prev/next-only navigation with no total page count shown (simpler, fast).
**Warning signs:** `/api/timeline` response time increases linearly with dataset size.

---

## Code Examples

Verified patterns from project schema and official sources:

### Flask Route — Timeline API
```python
# Source: https://flask.palletsprojects.com/en/stable/patterns/sqlite3/ + schema.sql
from flask import Blueprint, jsonify, request, current_app
from .queries import get_db, get_timeline_page, epoch_range_from_params

dashboard_bp = Blueprint("dashboard", __name__)

@dashboard_bp.route("/api/timeline")
def api_timeline():
    try:
        from_epoch, to_epoch = epoch_range_from_params(request.args)
    except ValueError:
        return jsonify({"error": "invalid date range"}), 400
    page = max(1, int(request.args.get("page", 1)))
    page_size = 25
    rows = get_timeline_page(get_db(), from_epoch, to_epoch, page, page_size)
    return jsonify({"outages": rows, "page": page, "page_size": page_size})
```

### Python — Epoch Range Helper
```python
# Source: project pattern (UTC-safe, SCRP-11 normalization-on-read)
from datetime import datetime, timezone, timedelta

PRESET_DAYS = {"7d": 7, "30d": 30, "90d": 90, "1y": 365}

def epoch_range_from_params(args) -> tuple[int, int]:
    range_key = args.get("range", "7d")
    now = datetime.now(timezone.utc)
    if range_key in PRESET_DAYS:
        days = PRESET_DAYS[range_key]
        return int((now - timedelta(days=days)).timestamp()), int(now.timestamp())
    # Custom range: ?from=YYYY-MM-DD&to=YYYY-MM-DD
    from_str = args.get("from")
    to_str = args.get("to")
    if not from_str or not to_str:
        raise ValueError("custom range requires from and to")
    from_dt = datetime.fromisoformat(from_str).replace(tzinfo=timezone.utc)
    to_dt = datetime.fromisoformat(to_str).replace(tzinfo=timezone.utc)
    return int(from_dt.timestamp()), int(to_dt.timestamp())
```

### Flask Test Client Pattern
```python
# Source: https://flask.palletsprojects.com/en/stable/testing/
import pytest
from dashboard import create_app
from scraper.storage import init_db

@pytest.fixture
def client(tmp_path):
    db_path = str(tmp_path / "test.db")
    conn = init_db(db_path)
    conn.close()
    app = create_app(db_path)
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c

def test_timeline_empty(client):
    r = client.get("/api/timeline?range=7d")
    assert r.status_code == 200
    data = r.get_json()
    assert data["outages"] == []
```

### Jinja2 Template — Planned/Unplanned Badge
```html
{# Source: project decision — is_planned=1 for SO_ cause codes (SCRP-09) #}
{% if outage.is_planned %}
  <span class="px-2 py-0.5 rounded text-xs font-medium bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-200">
    Planned
  </span>
{% else %}
  <span class="px-2 py-0.5 rounded text-xs font-medium bg-orange-100 text-orange-800 dark:bg-orange-900 dark:text-orange-200">
    Unplanned
  </span>
{% endif %}
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Leaflet `L.map()` factory | Still `L.map()` in v1.9.4 (v2.0 alpha uses `new Map()`) | v2.0-alpha only | Use `L.map()` — stable API for production |
| Tailwind CSS CDN static build | Play CDN script tag (dynamic JIT in browser) | Tailwind v3 | No build step; slight FOUC risk; acceptable for this project |
| `darkMode: 'class'` requiring JS toggle | `darkMode: 'media'` for pure OS preference | Tailwind v3 default | Simpler — no JS needed for the OS-respecting variant |

**Deprecated/outdated:**
- Leaflet 1.x factory functions (`L.marker`, `L.map`): still valid in 1.9.4, being phased to constructors in 2.0-alpha. Use 1.9.4 API.
- `flask.g._database` pattern: replaced by `flask.g.db` key in modern Flask docs. Use `if "db" not in g`.

---

## Open Questions

1. **`run_api.py` entry point**
   - What we know: `run_api.py` was decided in PROJECT.md as the Flask process entry point. `main.py` currently exists but is a placeholder.
   - What's unclear: Whether `run_api.py` should replace or supplement `main.py`.
   - Recommendation: Create `run_api.py` that calls `create_app()` and runs it; leave `main.py` untouched.

2. **`outages.db` path for production vs tests**
   - What we know: Scraper uses `outages.db` in project root. `init_db(db_path)` accepts a path.
   - What's unclear: Whether `run_api.py` hardcodes the path or reads it from env/config.
   - Recommendation: Read from env var `OUTAGES_DB` with default `outages.db` (matching scraper convention using python-dotenv already installed).

3. **Tailwind CDN production suitability**
   - What we know: Tailwind docs explicitly say Play CDN is "designed for development purposes only" and not recommended for production.
   - What's unclear: Whether this matters for a local-first personal project.
   - Recommendation: Accept CDN for this phase (explicitly decided by user). Note that a `uv run tailwindcss` build step could be added in a future phase if needed. The FOUC risk is low for a local utility tool.

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 8.x (already installed) |
| Config file | `pyproject.toml` — `[tool.pytest.ini_options]` `testpaths = ["tests"]` |
| Quick run command | `uv run pytest tests/test_dashboard.py -x -q` |
| Full suite command | `uv run pytest tests/ -q` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| DASH-01 | `/api/timeline` returns paginated outage list ordered by first_seen DESC | integration | `uv run pytest tests/test_dashboard.py::test_timeline_returns_outages -x` | Wave 0 |
| DASH-01 | Pagination prev/next params work correctly | integration | `uv run pytest tests/test_dashboard.py::test_timeline_pagination -x` | Wave 0 |
| DASH-02 | `range=7d` preset filters to last 7 days | integration | `uv run pytest tests/test_dashboard.py::test_timeline_filter_preset -x` | Wave 0 |
| DASH-02 | Custom `from`/`to` date params filter correctly | integration | `uv run pytest tests/test_dashboard.py::test_timeline_filter_custom -x` | Wave 0 |
| DASH-02 | Filter state round-trips via URL query params | integration | `uv run pytest tests/test_dashboard.py::test_filter_url_params -x` | Wave 0 |
| DASH-03 | `/api/outage/<fingerprint>` returns full detail with latest snapshot | integration | `uv run pytest tests/test_dashboard.py::test_outage_detail -x` | Wave 0 |
| DASH-03 | Duration formatted as "Xh Ym" for resolved, "Ongoing" for unresolved | unit | `uv run pytest tests/test_dashboard.py::test_format_duration -x` | Wave 0 |
| DASH-04 | `/api/freshness` returns last successful scrape epoch | integration | `uv run pytest tests/test_dashboard.py::test_freshness_endpoint -x` | Wave 0 |
| DASH-04 | Freshness returns null/none when no successful polls exist | integration | `uv run pytest tests/test_dashboard.py::test_freshness_empty -x` | Wave 0 |
| DASH-05 | Timeline entries include `is_planned` flag | integration | `uv run pytest tests/test_dashboard.py::test_timeline_is_planned_field -x` | Wave 0 |

### Sampling Rate
- **Per task commit:** `uv run pytest tests/test_dashboard.py -x -q`
- **Per wave merge:** `uv run pytest tests/ -q`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `tests/test_dashboard.py` — covers all DASH-01 through DASH-05 test cases above
- [ ] `dashboard/__init__.py` — app factory (needed before tests can import)
- [ ] `dashboard/routes.py` — blueprint (needed before test_client can find routes)
- [ ] `dashboard/queries.py` — SQL helpers including `format_duration`
- [ ] Framework already installed: `uv run pytest` works today

---

## Sources

### Primary (HIGH confidence)
- [Flask 3.1.x official docs — SQLite3 pattern](https://flask.palletsprojects.com/en/stable/patterns/sqlite3/) — `get_db()`, `row_factory`, `teardown_appcontext`
- [Flask 3.1.x official docs — Blueprints](https://flask.palletsprojects.com/en/stable/blueprints/) — Blueprint registration, url_prefix
- [Leaflet.js official site](https://leafletjs.com/) — CDN URLs, `L.map()`, `invalidateSize()`, tile layer
- [Tailwind CSS v3 Play CDN docs](https://v3.tailwindcss.com/docs/installation/play-cdn) — CDN script tag, `tailwind.config`, dark mode
- [Tailwind CSS dark mode docs](https://tailwindcss.com/docs/dark-mode) — `darkMode: 'media'` for prefers-color-scheme
- `db/schema.sql` + `db/migrations/002_lifecycle.sql` (this repo) — definitive table/column reference
- `scraper/storage.py` (this repo) — `init_db()`, `sqlite3.Row` patterns to replicate

### Secondary (MEDIUM confidence)
- [SQLite pagination via slingacademy](https://www.slingacademy.com/article/python-sqlite3-pagination-examples/) — LIMIT/OFFSET verified against SQLite docs
- [Leaflet 2.0 alpha announcement](https://leafletjs.com/2025/05/18/leaflet-2.0.0-alpha.html) — confirms 1.9.4 is stable production; 2.0 is alpha only

### Tertiary (LOW confidence)
- Community pattern for `invalidateSize()` in hidden panels — widely documented but no single authoritative source; treat as established community knowledge.

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — Flask/Jinja2/Tailwind CDN/Leaflet all verified against official docs and locked in CONTEXT.md
- Architecture: HIGH — Flask blueprint + `flask.g` DB pattern from official Flask docs; SQL from existing schema
- Pitfalls: MEDIUM — Leaflet FOUC and WAL reader pitfalls from community sources + project schema knowledge; SQLite injection from official parameterized query guidance
- Test map: HIGH — requirements are concrete and map directly to testable Flask routes and pure Python functions

**Research date:** 2026-03-11
**Valid until:** 2026-06-11 (Flask 3.1 and Leaflet 1.9.4 are stable; Tailwind CDN URL stable)
