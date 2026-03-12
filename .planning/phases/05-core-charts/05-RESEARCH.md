# Phase 5: Core Charts - Research

**Researched:** 2026-03-11
**Domain:** Chart.js via CDN, SQLite aggregation queries, Flask API routes, Tailwind responsive layout
**Confidence:** HIGH

## Summary

Phase 5 adds a three-chart analytics section to the existing dashboard. All charts use Chart.js loaded via CDN (consistent with Tailwind and Leaflet already in the project). The backend work is replacing three stub functions in `analytics_queries.py` with real SQL GROUP BY queries, then wiring four new Flask routes. The frontend work is appending an analytics section below the existing timeline in `index.html`.

The database schema is fully in place: `outages` has `cause`, `lat_rounded`, `lng_rounded`, `first_seen_snapshot_id`, and the Phase 4 migration added analytics indexes on `cause` and `resolved_at`. The only data needed for all three queries lives in `outages` joined to `snapshots` (for the epoch range filter via `s_first.scraped_at`). No new migrations are required.

Chart.js 4.x is the current major version. It loads from CDN as a single UMD bundle. Disabling animations is a single config option (`animation: false`). Horizontal bar charts use `indexAxis: 'y'` rather than a separate chart type.

**Primary recommendation:** Load Chart.js 4 from jsDelivr CDN, implement all three SQL queries against the existing schema, wire four routes in `routes.py`, then render the analytics section as a new `<section>` in `index.html` below `<main>`.

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**Cause Code Labels**
- Display raw cause codes as-is (e.g. "SO_Repr", "SW_OP")
- NULL causes display as "Unknown"
- No human-readable mapping table

**Area/Neighbourhood Naming**
- Use rounded lat/lng grid labels (e.g. "45.39, -75.70")
- Value is in relative ranking, not exact label

**Chart Layout & Placement**
- Charts go in a new analytics section below the existing timeline on the same page
- Section has a heading ("Analytics") and the cause filter dropdown at the top
- Three charts stacked vertically on mobile, 2+1 grid on desktop (frequency chart full-width top row, cause breakdown and area rankings side-by-side bottom row)
- Frequency chart is a vertical bar chart (daily buckets); cause breakdown and area rankings are horizontal bar charts

**Cause Filter Interaction**
- Dropdown positioned at the top of the analytics section, next to the "Analytics" heading
- Default is "All causes" (no filter applied)
- Selecting a cause re-fetches all three charts with the `cause_code` parameter
- "All causes" option clears the filter — simple select element, no multi-select

**Chart Library**
- Use Chart.js via CDN — no build step
- Animations disabled
- No tooltips beyond Chart.js defaults

**API Design**
- Three new endpoints: `/api/analytics/frequency`, `/api/analytics/cause-breakdown`, `/api/analytics/area-rankings`
- All accept `range` (reuse `epoch_range_from_params`) and optional `cause` query param
- Responses capped at 500 data points
- `/api/analytics/cause-options` endpoint returns cause filter dropdown values

### Claude's Discretion
- Chart colors and styling
- Exact responsive breakpoints for the 2+1 grid
- Loading states while charts fetch
- Empty state if no data in the selected range
- Whether frequency chart shows daily or weekly toggle

### Deferred Ideas (OUT OF SCOPE)

None — discussion stayed within phase scope
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| ANLY-01 | User can view outage frequency chart over time (daily/weekly aggregation) | SQL: `GROUP BY date(start_time)` on outages joined to snapshots; Chart.js bar chart |
| ANLY-02 | User can view area/neighbourhood rankings by outage history | SQL: `GROUP BY lat_rounded, lng_rounded ORDER BY count DESC LIMIT 500`; Chart.js horizontal bar |
| ANLY-05 | User can filter analytics by cause category | `/api/analytics/cause-options` populates `<select>`; all three chart endpoints accept optional `cause` param |
| ANLY-06 | User can view cause breakdown by area | SQL: `GROUP BY cause ORDER BY count DESC`; Chart.js horizontal bar |
</phase_requirements>

---

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| Chart.js | 4.x (latest 4.4.x) | Bar chart rendering | Locked decision; CDN-compatible UMD bundle; widely used, no build step required |
| SQLite (via Python stdlib) | already in project | Aggregation queries | All analytics data lives in existing `outages.db` |
| Flask Blueprint | already in project | API routing | Established pattern in `dashboard/routes.py` |
| Tailwind CSS | CDN (already loaded) | Analytics section styling | Locked decision; all existing UI uses Tailwind utilities |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| jsDelivr CDN | — | Serve Chart.js bundle | Preferred CDN; reliable, no SRI drift issues |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Chart.js CDN | Plotly, ECharts | Larger bundles, overkill for three simple charts |
| `date(start_time)` SQLite | strftime | Both work; `date()` is cleaner for day bucketing |

**Installation (CDN — no npm):**
```html
<script src="https://cdn.jsdelivr.net/npm/chart.js@4/dist/chart.umd.min.js"></script>
```

---

## Architecture Patterns

### Recommended Project Structure

No new files or directories needed. Changes are:
```
dashboard/
├── analytics_queries.py   # Replace 3 stubs with real SQL (keep signatures)
├── routes.py              # Add 4 new @dashboard_bp.route() handlers
└── templates/dashboard/
    └── index.html         # Append analytics <section> below <main>; add Chart.js CDN tag
```

### Pattern 1: SQL Aggregation for Frequency Chart

**What:** Group outages by calendar date (UTC) filtered to the epoch range, with optional cause filter and 500-row cap.

**When to use:** `outage_frequency()` stub replacement.

The epoch range filter must go through `snapshots.scraped_at` (consistent with how the existing timeline query works — `first_seen_snapshot_id` → `s_first.scraped_at BETWEEN from_epoch AND to_epoch`). `outages.start_time` is a TEXT ISO string from Kubra and is NOT used for range queries.

```python
# Source: schema.sql + existing _TIMELINE_SQL pattern in queries.py
_FREQ_SQL = """
    SELECT date(s.scraped_at, 'unixepoch') AS day, COUNT(*) AS cnt
    FROM outages o
    JOIN snapshots s ON s.id = o.first_seen_snapshot_id
    WHERE s.scraped_at BETWEEN ? AND ?
      {cause_clause}
    GROUP BY day
    ORDER BY day
    LIMIT 500
"""

def outage_frequency(db, from_epoch, to_epoch, cause_code=None):
    if cause_code is not None:
        sql = _FREQ_SQL.format(cause_clause="AND o.cause = ?")
        rows = db.execute(sql, (from_epoch, to_epoch, cause_code)).fetchall()
    else:
        sql = _FREQ_SQL.format(cause_clause="")
        rows = db.execute(sql, (from_epoch, to_epoch)).fetchall()
    return {"buckets": [{"date": r[0], "count": r[1]} for r in rows]}
```

### Pattern 2: SQL Aggregation for Cause Breakdown

**What:** Count outages by cause code, ordered descending, with optional self-filter and 500-row cap.

**When `cause_code` is passed:** the result set contains only that one cause (count of outages matching it). This is still useful for the UI to display the filtered frequency alongside.

```python
_CAUSE_SQL = """
    SELECT COALESCE(o.cause, 'Unknown') AS cause, COUNT(*) AS cnt
    FROM outages o
    JOIN snapshots s ON s.id = o.first_seen_snapshot_id
    WHERE s.scraped_at BETWEEN ? AND ?
      {cause_clause}
    GROUP BY o.cause
    ORDER BY cnt DESC
    LIMIT 500
"""
```

### Pattern 3: SQL Aggregation for Area Rankings

**What:** Group by rounded lat/lng grid cell, order by count descending, cap at 500.

```python
_AREA_SQL = """
    SELECT
        CAST(ROUND(o.lat_rounded, 2) AS TEXT) || ',' ||
        CAST(ROUND(o.lng_rounded, 2) AS TEXT) AS area,
        COUNT(*) AS cnt
    FROM outages o
    JOIN snapshots s ON s.id = o.first_seen_snapshot_id
    WHERE s.scraped_at BETWEEN ? AND ?
      AND o.lat_rounded IS NOT NULL
      {cause_clause}
    GROUP BY o.lat_rounded, o.lng_rounded
    ORDER BY cnt DESC
    LIMIT 500
"""
```

Note: `lat_rounded` and `lng_rounded` are stored as `REAL` (4-decimal precision per schema). Formatting them to 2 decimal places in SQL produces the grid label (e.g. "45.39,-75.70").

### Pattern 4: Flask Route for Analytics Endpoints

**What:** Four new routes following the exact same shape as `/api/timeline`.

```python
# Source: existing routes.py pattern
from .analytics_queries import (
    outage_frequency, cause_breakdown, area_rankings, cause_filter_options
)

@dashboard_bp.route("/api/analytics/frequency")
def api_analytics_frequency():
    try:
        from_epoch, to_epoch = epoch_range_from_params(request.args)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    cause = request.args.get("cause") or None
    db = get_db()
    return jsonify(outage_frequency(db, from_epoch, to_epoch, cause_code=cause))

# Repeat pattern for /cause-breakdown and /area-rankings
# cause-options has no epoch range:
@dashboard_bp.route("/api/analytics/cause-options")
def api_analytics_cause_options():
    return jsonify(cause_filter_options(get_db()))
```

### Pattern 5: Chart.js Initialization (Disable Animations)

**What:** Per the success criteria, all charts must have animations disabled.

```javascript
// Source: Chart.js 4.x docs — https://www.chartjs.org/docs/latest/configuration/animations.html
const chart = new Chart(ctx, {
  type: 'bar',
  data: { ... },
  options: {
    animation: false,          // disable all animations
    responsive: true,
    maintainAspectRatio: false,
  }
});
```

Horizontal bars use `indexAxis: 'y'`:
```javascript
options: {
  animation: false,
  indexAxis: 'y',   // makes it a horizontal bar chart
  responsive: true,
  maintainAspectRatio: false,
}
```

### Pattern 6: Frontend Fetch and Chart Update Flow

**What:** On page load and on cause-filter change, fetch all three chart endpoints in parallel, then update/destroy-and-recreate Chart.js instances.

```javascript
let charts = {};  // { frequency: Chart, causeBreakdown: Chart, areaRankings: Chart }

async function loadAnalytics() {
  const params = getUrlParams();
  const rangeStr = buildRangeQuery(params);   // same range/from/to as timeline
  const cause = currentCause || '';
  const causeParam = cause ? `&cause=${encodeURIComponent(cause)}` : '';

  const [freqResp, causeResp, areaResp] = await Promise.all([
    fetch(`/api/analytics/frequency?${rangeStr}${causeParam}`),
    fetch(`/api/analytics/cause-breakdown?${rangeStr}${causeParam}`),
    fetch(`/api/analytics/area-rankings?${rangeStr}${causeParam}`),
  ]);
  // ... parse JSON, update chart instances
}
```

Chart instances must be destroyed before recreation if data changes (Chart.js 4 requirement — calling `chart.destroy()` prevents canvas re-use errors).

### Anti-Patterns to Avoid

- **Querying `outages.start_time` for epoch range filtering:** `start_time` is a TEXT ISO string from Kubra, not indexed as epoch. Always join to `snapshots.scraped_at` via `first_seen_snapshot_id`.
- **Not destroying Chart instances before update:** Chart.js 4 throws `Canvas is already in use` if you call `new Chart()` on a canvas that already has a chart. Always call `chart.destroy()` first.
- **Passing `cause=""` instead of `None` to Python:** The Flask route should normalize `request.args.get("cause") or None` — empty string from the dropdown "All causes" option must be treated as no filter.
- **Forgetting `NULL` for cause in area label:** `lat_rounded` or `lng_rounded` may be NULL if the Kubra marker had no location. Filter with `WHERE o.lat_rounded IS NOT NULL` to avoid `null,null` area labels.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Bar chart rendering | Custom SVG/Canvas drawing | Chart.js 4 | Axis scaling, responsive sizing, accessibility — all handled |
| Epoch range parsing | New param parsing logic | `epoch_range_from_params()` (already exists) | Handles all presets, custom dates, defaults |
| Cause dropdown population | Hardcoded list | `/api/analytics/cause-options` wrapping `cause_filter_options()` | Database-driven; survives new cause codes appearing |

**Key insight:** The stub signatures in `analytics_queries.py` are the exact interface — don't change them. Replace body only.

---

## Common Pitfalls

### Pitfall 1: `start_time` TEXT vs epoch for range filtering

**What goes wrong:** Writing `WHERE o.start_time >= ?` with an epoch integer fails silently — the TEXT comparison against an integer always passes or always fails depending on SQLite type affinity. Results appear for wrong date ranges.

**Why it happens:** `outages.start_time` is stored verbatim as ISO text ("2026-01-01T00:00:00Z"). The epoch range is only reliable via `snapshots.scraped_at`.

**How to avoid:** Always join `snapshots s ON s.id = o.first_seen_snapshot_id` and filter `s.scraped_at BETWEEN ? AND ?`.

**Warning signs:** Chart shows data outside the selected time range preset.

### Pitfall 2: Chart.js canvas already in use

**What goes wrong:** Switching cause filter re-runs `loadAnalytics()`, calls `new Chart(canvas, ...)` on a canvas that already has a Chart.js instance → `Error: Canvas is already in use`.

**Why it happens:** Chart.js 4 attaches an internal reference to the canvas element.

**How to avoid:** Store chart instances in a module-level object and call `instance.destroy()` before creating a new one.

**Warning signs:** Console error "Canvas is already in use. Chart with ID X must be destroyed before the canvas can be reused."

### Pitfall 3: Empty analytics section on sub-day ranges

**What goes wrong:** User selects `1h` preset. The frequency chart groups by day — there may be 0 or 1 bucket. Cause and area charts may also be sparse.

**Why it happens:** Sub-day ranges are valid for the timeline but produce nearly empty buckets for daily aggregation.

**How to avoid:** Render an empty-state message ("No data for this range") when the API returns an empty list. Don't hide the chart canvas entirely — just show a message overlay.

### Pitfall 4: `cause` query param empty string vs absent

**What goes wrong:** The "All causes" `<option>` has `value=""`. JavaScript sends `cause=` (empty string) to the API. Python does `cause_code = request.args.get("cause")` → `""`. SQL `WHERE o.cause = ""` returns 0 rows.

**How to avoid:** Normalize in the route: `cause = request.args.get("cause") or None`. Also normalize in JS: don't append `&cause=` if value is empty.

---

## Code Examples

### SQLite date bucketing (verified pattern)
```python
# SQLite date() function with unixepoch modifier — converts epoch int to YYYY-MM-DD string
# Source: SQLite date/time functions docs https://www.sqlite.org/lang_datefunc.html
db.execute(
    "SELECT date(scraped_at, 'unixepoch') AS day, COUNT(*) AS cnt "
    "FROM snapshots GROUP BY day ORDER BY day"
)
```

### Chart.js 4 horizontal bar (verified pattern)
```javascript
// Source: Chart.js 4.x docs https://www.chartjs.org/docs/latest/charts/bar.html
new Chart(ctx, {
  type: 'bar',
  data: {
    labels: ['OH_TREE', 'STORMWIND', 'Unknown'],
    datasets: [{
      label: 'Outages',
      data: [5, 4, 3],
      backgroundColor: 'rgba(59, 130, 246, 0.7)',  // Tailwind blue-500
    }]
  },
  options: {
    animation: false,
    indexAxis: 'y',
    responsive: true,
    maintainAspectRatio: false,
    plugins: { legend: { display: false } },
    scales: { x: { beginAtZero: true } },
  }
});
```

### Cause filter dropdown HTML pattern
```html
<select id="cause-select" onchange="onCauseChange(this.value)"
        class="text-sm px-3 py-1.5 rounded border border-slate-300 dark:border-slate-600
               bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-200">
  <option value="">All causes</option>
  <!-- populated by loadCauseOptions() -->
</select>
```

### Responsive 2+1 grid layout
```html
<!-- frequency chart: full width -->
<div class="w-full">
  <canvas id="chart-frequency" class="h-64"></canvas>
</div>
<!-- cause breakdown + area rankings: side-by-side on md+ -->
<div class="grid grid-cols-1 md:grid-cols-2 gap-6">
  <div><canvas id="chart-cause" class="h-64"></canvas></div>
  <div><canvas id="chart-area" class="h-64"></canvas></div>
</div>
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Chart.js horizontal bar type `horizontalBar` | `type: 'bar'` + `indexAxis: 'y'` | Chart.js v3 | The `horizontalBar` type was removed in v3; using it causes "no registered controller" error |
| Chart.js animate by default | `animation: false` explicit | Always available | Must be set explicitly — default is animated |

**Deprecated/outdated:**
- `type: 'horizontalBar'`: Removed in Chart.js v3. Use `type: 'bar'` with `options.indexAxis: 'y'`.

---

## Open Questions

1. **Frequency chart daily vs. weekly toggle**
   - What we know: Success criteria says "daily/weekly"; CONTEXT.md marks this as Claude's discretion
   - What's unclear: Whether to implement a toggle UI or just pick one
   - Recommendation: Default to daily. Add a simple "Daily / Weekly" toggle if the planner includes it in a discrete task; otherwise daily only is sufficient for ANLY-01

2. **Loading state implementation**
   - What we know: CONTEXT.md marks this as Claude's discretion
   - Recommendation: Show a "Loading…" text inside each chart container div while fetches are in flight; replace with canvas once data arrives. Avoids flicker of empty chart axes.

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest (already installed, see `tests/`) |
| Config file | none detected — pytest discovers tests via convention |
| Quick run command | `pytest tests/test_analytics_queries.py -x -q` |
| Full suite command | `pytest -x -q` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| ANLY-01 | `outage_frequency()` returns `{"buckets": [...]}` with real SQL | unit | `pytest tests/test_analytics_queries.py::test_outage_frequency_shape -x` | ✅ (shape test exists; body is stub — will pass after real SQL too) |
| ANLY-01 | `outage_frequency()` returns only data within epoch range | unit | `pytest tests/test_analytics_queries.py -x -k frequency` | ❌ Wave 0 — needs range-boundary test |
| ANLY-01 | `/api/analytics/frequency` route returns 200 | integration | `pytest tests/test_dashboard.py -x -k analytics` | ❌ Wave 0 |
| ANLY-02 | `area_rankings()` returns `{"rankings": [...]}` with real SQL | unit | `pytest tests/test_analytics_queries.py::test_area_rankings_shape -x` | ✅ (shape test exists) |
| ANLY-02 | `area_rankings()` excludes NULL lat/lng rows | unit | `pytest tests/test_analytics_queries.py -x -k area` | ❌ Wave 0 |
| ANLY-05 | `/api/analytics/cause-options` returns distinct causes | integration | `pytest tests/test_dashboard.py -x -k cause_options` | ❌ Wave 0 |
| ANLY-05 | All chart endpoints accept `cause` param and filter | unit | `pytest tests/test_analytics_queries.py -x -k cause_code` | ✅ shape exists; ❌ filtering correctness test needed |
| ANLY-06 | `cause_breakdown()` returns `{"breakdown": [...]}` with real SQL | unit | `pytest tests/test_analytics_queries.py::test_cause_breakdown_shape -x` | ✅ (shape test exists) |
| ANLY-06 | `cause_breakdown()` maps NULL cause to "Unknown" | unit | `pytest tests/test_analytics_queries.py -x -k cause_breakdown` | ❌ Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest tests/test_analytics_queries.py -x -q`
- **Per wave merge:** `pytest -x -q`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `tests/test_analytics_queries.py` — add range-boundary tests for `outage_frequency`, NULL-exclusion test for `area_rankings`, NULL-cause → "Unknown" test for `cause_breakdown`, and cause-filter correctness tests (needs real data fixtures, not stubs)
- [ ] `tests/test_dashboard.py` — add route tests for all 4 new analytics endpoints (pattern: existing route tests in that file)

*(Existing shape tests in `test_analytics_queries.py` currently test stub return values — they will continue passing after real SQL is in place since shapes are identical. New behavioral tests require inserting real fixture data and asserting correct filtering/bucketing.)*

---

## Sources

### Primary (HIGH confidence)
- Direct read of `dashboard/analytics_queries.py` — stub signatures, return shapes
- Direct read of `db/schema.sql` — table and column names, types
- Direct read of `db/migrations/002_lifecycle.sql`, `003_analytics_indexes.sql` — available indexes
- Direct read of `dashboard/queries.py` — `epoch_range_from_params`, `get_db` patterns
- Direct read of `dashboard/routes.py` — blueprint route pattern
- Direct read of `dashboard/templates/dashboard/index.html` — CDN loading pattern, Tailwind usage
- Direct read of `tests/test_analytics_queries.py` — existing shape tests

### Secondary (MEDIUM confidence)
- Chart.js 4.x documentation — `animation: false`, `indexAxis: 'y'`, `chart.destroy()` requirement (well-established v4 API, stable since 2021)
- SQLite `date(x, 'unixepoch')` — documented SQLite date function, verified stable

### Tertiary (LOW confidence)
- jsDelivr as preferred CDN — community convention; no official Chart.js CDN preference stated

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — Chart.js CDN is a locked decision; all other libraries are already in the project
- Architecture: HIGH — SQL patterns derived directly from existing schema and query code; Chart.js patterns from stable v4 API
- Pitfalls: HIGH — derived from schema inspection (TEXT start_time, REAL lat_rounded) and Chart.js v4 breaking changes (horizontalBar removed)

**Research date:** 2026-03-11
**Valid until:** 2026-06-11 (Chart.js 4.x is stable; SQLite date functions are stable)
