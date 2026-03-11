# Architecture Research

**Domain:** Flask/SQLite analytics dashboard extension (v1.1)
**Researched:** 2026-03-11
**Confidence:** HIGH — based on direct inspection of existing codebase

## Standard Architecture

### System Overview

```
┌──────────────────────────────────────────────────────────┐
│                     Browser (Client)                      │
│   index.html — Chart.js, Tailwind, Leaflet, vanilla JS   │
│   /api/timeline  /api/analytics/*  /api/export/*         │
└──────────────────┬───────────────────────────────────────┘
                   │ HTTP
┌──────────────────▼───────────────────────────────────────┐
│                  Flask (run_api.py)                        │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              dashboard Blueprint                     │  │
│  │  routes.py          queries.py    analytics_queries  │  │
│  │  (existing+new)     (extend)      (NEW FILE)         │  │
│  └──────────────────────────┬────────────────────────── ┘  │
│                             │ per-request sqlite3.connect  │
└─────────────────────────────┼────────────────────────────┘
                              │ WAL mode, read-only queries
┌─────────────────────────────▼────────────────────────────┐
│                   outages.db (SQLite)                     │
│  snapshots  outages  outage_snapshots  scraper_metrics    │
└───────────────────────────────────────────────────────────┘
                              ▲
┌─────────────────────────────┴────────────────────────────┐
│              run_scraper.py (APScheduler)                  │
│  Writes every 15 min. Separate OS process.                │
└──────────────────────────────────────────────────────────┘
```

### Component Responsibilities

| Component | Responsibility | Status |
|-----------|---------------|--------|
| `dashboard/__init__.py` | Flask app factory; db_path injection | Existing — no change |
| `dashboard/queries.py` | DB connection, epoch helpers, timeline/detail/freshness queries | Existing — extend epoch presets + cause filter |
| `dashboard/routes.py` | Blueprint route handlers | Existing — add analytics + export routes |
| `dashboard/analytics_queries.py` | All aggregation SQL for charts, heatmap, rankings, ETR, histogram | NEW |
| `dashboard/templates/dashboard/index.html` | Single-page dashboard; Chart.js charts rendered client-side | Existing — add analytics section, chart canvases, cause filter |
| `db/schema.sql` | Persistent schema | Existing — add `resolved_at` index; verify `etr_timestamp` column |

## Recommended Project Structure

```
dashboard/
├── __init__.py               # app factory (no change)
├── queries.py                # extend: epoch presets for granular ranges; cause filter on timeline
├── analytics_queries.py      # NEW: all aggregation query functions
├── routes.py                 # extend: /api/analytics/* and /api/export/* routes
└── templates/
    └── dashboard/
        └── index.html        # extend: analytics section, chart canvases, cause <select>, granular presets

db/
└── schema.sql                # add resolved_at index on outages; verify etr_timestamp in outage_snapshots
```

### Structure Rationale

- **`analytics_queries.py` as a new file:** Keeps `queries.py` untouched (reduces regression risk). Aggregation queries are longer, structurally different from row-fetch queries, and need independent unit tests.
- **No new blueprint:** All features live in the existing `dashboard_bp`. A second blueprint adds indirection with no benefit at this scale.
- **Client-side chart rendering:** Chart.js already loaded via CDN. API endpoints return JSON; browser renders charts. Avoids server-side image generation dependencies (matplotlib etc.).

## Architectural Patterns

### Pattern 1: API endpoint per analytics feature

**What:** Each chart gets its own `/api/analytics/<feature>` route returning JSON. The browser fetches these in parallel after page load.
**When to use:** Chart data has independent filter shapes — calendar heatmap needs date-bucketed data, histogram needs duration buckets, neither fits the existing timeline API shape.
**Trade-offs:** Multiple HTTP round-trips on page load; simpler server code; each endpoint independently cacheable later.

**Example:**
```python
# routes.py additions
@dashboard_bp.route("/api/analytics/frequency")
def api_frequency():
    from_epoch, to_epoch = epoch_range_from_params(request.args)
    granularity = request.args.get("granularity", "daily")  # daily | weekly
    cause = request.args.get("cause")
    db = get_db()
    return jsonify(get_frequency_series(db, from_epoch, to_epoch, granularity, cause=cause))

@dashboard_bp.route("/api/analytics/area-rankings")
def api_area_rankings():
    from_epoch, to_epoch = epoch_range_from_params(request.args)
    cause = request.args.get("cause")
    db = get_db()
    return jsonify(get_area_rankings(db, from_epoch, to_epoch, cause=cause))
```

### Pattern 2: Extend `epoch_range_from_params` for granular presets

**What:** Add sub-day presets (1hr, 6hr, 12hr, 1d, 3d) to the existing preset dict in `queries.py`. Change values from days to seconds to accommodate sub-day values.
**When to use:** Granular presets follow identical logic to existing presets — extending the mapping is the lowest-risk change.
**Trade-offs:** Minimal diff to tested code; all callers continue working unchanged.

**Example:**
```python
# queries.py — rename _PRESET_DAYS to _PRESET_SECONDS, values in seconds
_PRESET_SECONDS = {
    "1hr":  3600,
    "6hr":  6 * 3600,
    "12hr": 12 * 3600,
    "1d":   86400,
    "3d":   3 * 86400,
    "7d":   7 * 86400,
    "30d":  30 * 86400,
    "90d":  90 * 86400,
    "1y":   365 * 86400,
}
```

### Pattern 3: Cause filter as a pass-through query param

**What:** Add optional `cause` query param to existing and new endpoints. Query helpers accept `cause: str | None = None` and append `AND o.cause = ?` when set. URL query params already drive filter state (v1.0 decision).
**When to use:** Consistent with existing filter architecture — all filter state lives in the URL.
**Trade-offs:** No client-side state management needed; filters are bookmarkable by default.

**Example:**
```python
# analytics_queries.py
def get_frequency_series(
    db: sqlite3.Connection,
    from_epoch: int,
    to_epoch: int,
    granularity: str = "daily",
    cause: str | None = None,
) -> list[dict]:
    clause = "AND o.cause = ?" if cause else ""
    params = [from_epoch, to_epoch]
    if cause:
        params.append(cause)
    # ... SQL with clause injected
```

### Pattern 4: Export routes stream raw SQL results

**What:** `/api/export/outages.csv` and `/api/export/outages.json` use Flask `Response` with a generator to stream rows without buffering the full result set in memory.
**When to use:** Exports can be large (years of data). Streaming avoids OOM on the Flask process.
**Trade-offs:** Slightly more complex than `jsonify(list)` but safe for large result sets.

**Example:**
```python
import csv, io
from flask import Response, stream_with_context

@dashboard_bp.route("/api/export/outages.csv")
def export_csv():
    from_epoch, to_epoch = epoch_range_from_params(request.args)
    cause = request.args.get("cause")
    db = get_db()

    def generate():
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["fingerprint", "start_time", "cause", "lat", "lng",
                         "first_seen_at", "resolved_at", "cust_affected"])
        yield buf.getvalue(); buf.seek(0); buf.truncate()
        cursor = db.execute(export_sql, params)
        while batch := cursor.fetchmany(500):
            for row in batch:
                writer.writerow(row)
            yield buf.getvalue(); buf.seek(0); buf.truncate()

    return Response(
        stream_with_context(generate()),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=outages.csv"},
    )
```

## Data Flow

### Analytics Request Flow

```
User selects date range / cause filter (URL param change)
    ↓
JS fetches /api/analytics/<feature>?range=30d&cause=WIRE_DOWN
    ↓
routes.py handler — epoch_range_from_params() + cause param
    ↓
analytics_queries.py function (aggregation SQL)
    ↓ sqlite3.Connection from flask.g
SQLite (WAL read — concurrent with scraper writes)
    ↓
JSON response
    ↓
Chart.js renders chart in canvas element
```

### Export Flow

```
User clicks "Export CSV"
    ↓ anchor href /api/export/outages.csv?range=30d&cause=...
routes.py export handler
    ↓ streaming generator via cursor.fetchmany(500)
Streamed response
    ↓
Browser file download
```

### Key Data Flows

1. **Frequency chart:** `GROUP BY DATE(datetime(s_first.scraped_at, 'unixepoch'))` on `outages + snapshots` join — returns `[{date, count}]` for Chart.js bar chart.
2. **Calendar heatmap:** Same date-group query; output is a dict keyed by ISO date string. Client renders using Tailwind CSS grid + colour intensity classes — no extra library needed.
3. **Duration histogram:** `(o.resolved_at - s_first.scraped_at)` computed per outage; bucketed server-side into fixed bins (< 1hr, 1–4hr, 4–12hr, 12–24hr, > 24hr).
4. **ETR accuracy:** Requires `etr_timestamp` column in `outage_snapshots` (already in schema). Query: `etr_timestamp - resolved_at` where both are non-null — gives signed error in seconds.
5. **Area rankings:** `GROUP BY o.lat_rounded, o.lng_rounded ORDER BY COUNT(*) DESC`. Both columns already stored in `outages` table.
6. **Cause breakdown by area:** Same area grouping with `o.cause` as secondary group key — returns nested structure `[{lat, lng, causes: [{cause, count}]}]`.

## Integration Points

### Existing Code — What Changes

| File | Change Type | What Changes |
|------|-------------|-------------|
| `dashboard/queries.py` | Modify | `_PRESET_DAYS` dict → `_PRESET_SECONDS` with sub-day values; add optional `cause: str | None` param to `get_timeline_page()` and `_TIMELINE_COUNT_SQL` |
| `dashboard/routes.py` | Extend | Add 7 new routes: `/api/analytics/frequency`, `/api/analytics/area-rankings`, `/api/analytics/etr-accuracy`, `/api/analytics/duration-histogram`, `/api/analytics/calendar-heatmap`, `/api/export/outages.csv`, `/api/export/outages.json` |
| `dashboard/templates/dashboard/index.html` | Extend | Add analytics section with chart `<canvas>` elements; add cause `<select>` filter; add granular preset buttons (1hr–3d); wire new JS fetch calls |
| `db/schema.sql` | Possibly extend | Add `idx_outages_resolved_at` index; confirm `etr_timestamp` column exists in `outage_snapshots` |

### New Code

| File | Purpose |
|------|---------|
| `dashboard/analytics_queries.py` | All aggregation SQL functions: `get_frequency_series`, `get_area_rankings`, `get_etr_accuracy`, `get_duration_histogram`, `get_calendar_heatmap`, `stream_export_rows` |

### Internal Boundaries

| Boundary | Communication | Notes |
|----------|---------------|-------|
| `routes.py` ↔ `analytics_queries.py` | Direct function calls | Same pattern as `routes.py` → `queries.py` today |
| `routes.py` ↔ `queries.py` | Existing pattern preserved | `cause` added as optional kwarg — backward-compatible |
| Flask process ↔ SQLite | `flask.g` per-request connection (WAL) | Analytics queries are read-only; WAL allows concurrent scraper writes |

## Build Order

Build in this order — each step is independently testable before the next begins:

1. **Granular preset extension (`queries.py`)** — Convert `_PRESET_DAYS` to `_PRESET_SECONDS` with sub-day entries. Unit test the epoch math. No frontend changes. Lowest risk change.

2. **Cause filter on timeline** — Add optional `cause` param to `get_timeline_page()` and `_TIMELINE_COUNT_SQL`. Add `cause` pass-through to `api_timeline` route. Add `<select>` to frontend and wire to existing timeline fetch. Validate end-to-end before moving on.

3. **`analytics_queries.py` — aggregation functions** — Write all query functions in isolation. Each is independently unit-testable with a `tmp_path` DB (existing test pattern using `db_path` injection). No frontend dependency.

4. **Analytics API routes** — Add all `/api/analytics/*` routes to `routes.py`. Wire to functions from step 3. Verify JSON shapes via curl or integration tests before building charts.

5. **Frontend analytics section** — Add analytics tab/section to `index.html`. Add chart `<canvas>` elements. Wire Chart.js fetch calls to new API endpoints. The cause filter from step 2 drives analytics endpoints too — reuse the same `<select>`.

6. **Export routes** — Add `/api/export/outages.csv` and `/api/export/outages.json`. Depends only on `epoch_range_from_params` (step 1) and cause param (step 2). Can be built any time after step 2.

## Anti-Patterns

### Anti-Pattern 1: Server-side chart rendering

**What people do:** Use matplotlib or seaborn to generate PNGs server-side and serve as `<img>` tags.
**Why it's wrong:** Adds heavy dependency; charts are static (not interactive); re-filtering requires a full image regeneration round-trip. Chart.js is already loaded.
**Do this instead:** Return JSON from analytics endpoints; render in Chart.js canvas elements client-side.

### Anti-Pattern 2: Inline aggregation SQL in route handlers

**What people do:** Write `GROUP BY` queries directly inside route functions in `routes.py`.
**Why it's wrong:** Routes become untestable in isolation; duplicates query logic if multiple routes need similar aggregations; breaks the `queries.py` pattern already established.
**Do this instead:** All SQL in `analytics_queries.py` as named functions; routes only call those functions.

### Anti-Pattern 3: `fetchall()` for exports

**What people do:** `rows = db.execute(export_sql).fetchall()` then `jsonify(rows)`.
**Why it's wrong:** Loads full result set into Flask process memory. With years of outage data this could be hundreds of megabytes.
**Do this instead:** Stream exports using `cursor.fetchmany(500)` inside a generator passed to `flask.Response(stream_with_context(...))`.

### Anti-Pattern 4: New Blueprint for analytics

**What people do:** Create `analytics_bp` and register it separately in `create_app`.
**Why it's wrong:** Unnecessary indirection at this scale; splits related routes across two files; the existing `dashboard_bp` is the correct home for dashboard-adjacent features.
**Do this instead:** Add all new routes to the existing `dashboard_bp` in `routes.py`.

### Anti-Pattern 5: Computed duration in SQL for histogram

**What people do:** Compute `resolved_at - first_seen_at` in Python after fetching all rows.
**Why it's wrong:** Fetches thousands of rows to compute a 5-bin histogram.
**Do this instead:** Use a SQL CASE expression to bucket durations server-side and `GROUP BY` the bucket — returns 5 rows regardless of dataset size.

```sql
SELECT
    CASE
        WHEN (o.resolved_at - s_first.scraped_at) < 3600     THEN 'under_1hr'
        WHEN (o.resolved_at - s_first.scraped_at) < 14400    THEN '1_4hr'
        WHEN (o.resolved_at - s_first.scraped_at) < 43200    THEN '4_12hr'
        WHEN (o.resolved_at - s_first.scraped_at) < 86400    THEN '12_24hr'
        ELSE 'over_24hr'
    END AS bucket,
    COUNT(*) AS cnt
FROM outages o
JOIN snapshots s_first ON s_first.id = o.first_seen_snapshot_id
WHERE o.resolved_at IS NOT NULL
  AND s_first.scraped_at BETWEEN ? AND ?
GROUP BY bucket
```

## Scaling Considerations

| Scale | Architecture Adjustments |
|-------|--------------------------|
| Local single-user (current) | No changes — WAL concurrent reads handle scraper + Flask fine |
| Multi-user read-heavy | Add HTTP caching headers on analytics endpoints (`Cache-Control: max-age=60`); SQLite handles concurrent reads well in WAL mode |
| High-write (shorter polling) | Not a v1.1 concern; WAL already handles this |

### Scaling Priorities

1. **First bottleneck:** Aggregation queries scanning `outage_snapshots` without covering indexes. Verify `EXPLAIN QUERY PLAN` on each analytics query uses `idx_snapshots_scraped_at`; add `idx_outages_resolved_at` if ETR accuracy query needs it.
2. **Second bottleneck:** Repeated full-table scans on calendar heatmap for large date ranges. Addressed by the existing `idx_snapshots_scraped_at` index — confirm it is being used.

## Sources

- Direct inspection of `dashboard/queries.py` — per-request connection pattern, existing SQL, epoch helpers (HIGH confidence)
- Direct inspection of `dashboard/routes.py` — blueprint structure, existing route shapes (HIGH confidence)
- Direct inspection of `dashboard/__init__.py` — app factory, db_path injection (HIGH confidence)
- Direct inspection of `db/schema.sql` — table structure, existing indexes (HIGH confidence)
- Flask streaming documentation: https://flask.palletsprojects.com/en/3.1.x/patterns/streaming/ (MEDIUM — consistent with Flask 3.1 as used in this project)

---
*Architecture research for: Hydro Ottawa v1.1 Analytics — Flask/SQLite analytics extension*
*Researched: 2026-03-11*
