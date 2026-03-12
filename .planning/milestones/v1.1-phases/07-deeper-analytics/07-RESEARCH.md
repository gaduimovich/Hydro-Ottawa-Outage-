# Phase 7: Deeper Analytics - Research

**Researched:** 2026-03-12
**Domain:** SQLite aggregation, Chart.js histogram, Cal-Heatmap v4 calendar heatmap
**Confidence:** HIGH

## Summary

Phase 7 adds two new visualizations to the existing analytics section: a duration histogram (ANLY-04) and a GitHub-style calendar heatmap (VIZN-01). Both are additive — no existing routes or queries need changing, only new query functions, two new API routes, and new frontend sections in `index.html`.

The duration histogram is a standard Chart.js bar chart using fixed buckets (0-1h, 1-4h, 4-12h, 12h+). Duration is calculated in SQLite from `resolved_at - snapshots.scraped_at` (using `first_seen_snapshot_id` join), filtering to only resolved outages. Ongoing outages (NULL `resolved_at`) are excluded from the histogram.

The calendar heatmap uses Cal-Heatmap 4.2.4 (already pinned as a project decision) with D3.js v7 as its peer dependency, both loaded via CDN. The library natively distinguishes `null` (missing data) from `0` (zero outages), which maps directly to the scraper-downtime vs. zero-outage day requirement. The color scale uses `type: 'sqrt'` to prevent storm-day washout.

**Primary recommendation:** Use Chart.js 4 (already loaded) for the histogram; use Cal-Heatmap 4.2.4 + D3.js v7 via CDN for the heatmap. Both are additions to the existing analytics section with no structural changes to the backend.

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| ANLY-04 | User can view outage duration distribution histogram | New `duration_histogram()` query + `/api/analytics/duration-histogram` route + Chart.js bar chart with fixed buckets |
| VIZN-01 | User can view calendar heatmap of worst outage periods | New `daily_outage_counts()` query + `/api/analytics/daily-counts` route + Cal-Heatmap 4.2.4 with null=scraper-gap / 0=zero-outage distinction and sqrt color scale |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| Chart.js | 4 (CDN, already loaded) | Duration histogram bar chart | Already in use for Phase 5 charts; destroy-before-recreate pattern established |
| Cal-Heatmap | 4.2.4 (CDN) | Calendar heatmap | Project decision locked in STATE.md; 4.2.4 is current cdnjs version |
| D3.js | v7 (CDN) | Required peer dep for Cal-Heatmap 4 | Cal-Heatmap 4 requires D3 v6 or v7 |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pytest | (existing) | Backend query unit tests | All new query functions need shape + behavioral tests |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Cal-Heatmap 4.2.4 | Custom canvas heatmap | Cal-Heatmap handles date layout, navigation, missing-data styling; custom would be large scope |
| Chart.js histogram | Cal-Heatmap for histogram | Cal-Heatmap is calendar-only; Chart.js bar chart is the right fit |

**Installation (CDN additions to index.html):**
```html
<!-- D3.js v7 — required peer dep for Cal-Heatmap 4 -->
<script src="https://cdn.jsdelivr.net/npm/d3@7/dist/d3.min.js"></script>
<!-- Cal-Heatmap 4.2.4 -->
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/cal-heatmap/4.2.4/cal-heatmap.min.css">
<script src="https://cdnjs.cloudflare.com/ajax/libs/cal-heatmap/4.2.4/cal-heatmap.min.js"></script>
```

Note: `cal-heatmap.min.css` URL pattern follows cdnjs convention; verify the exact CSS filename against unpkg at `https://unpkg.com/cal-heatmap@4.2.4/dist/` before final implementation.

## Architecture Patterns

### Recommended Project Structure

New files follow the existing pattern — no structural changes:

```
dashboard/
├── analytics_queries.py    # Add duration_histogram() and daily_outage_counts()
├── routes.py               # Add /api/analytics/duration-histogram and /api/analytics/daily-counts
└── templates/dashboard/
    └── index.html          # Add histogram canvas + heatmap container in analytics section

tests/
├── test_analytics_queries.py   # Add tests for new query functions
└── test_analytics_routes.py    # Add integration tests for new routes (if file exists)
```

### Pattern 1: Duration Histogram Query (ANLY-04)

**What:** SQLite CASE expression bucketing `resolved_at - scraped_at` into fixed hour buckets, returning counts per bucket.

**When to use:** Fixed, non-configurable duration buckets as specified in success criteria.

**Key detail:** Duration source is `o.resolved_at - s.scraped_at` where `s` is the first_seen snapshot. Only resolved outages (WHERE `o.resolved_at IS NOT NULL`) are included. This matches the existing `format_duration()` approach in `queries.py`.

**Bucket boundaries (seconds):**
- 0-1h: `duration_s < 3600`
- 1-4h: `duration_s >= 3600 AND < 14400`
- 4-12h: `duration_s >= 14400 AND < 43200`
- 12h+: `duration_s >= 43200`

**Example:**
```python
# Source: established project pattern from analytics_queries.py
def duration_histogram(
    db: sqlite3.Connection,
    from_epoch: int,
    to_epoch: int,
    cause_code: str | None = None,
) -> dict:
    """Return count of resolved outages bucketed by duration.

    Returns:
        {"buckets": [{"label": "0-1h", "count": int}, ...]}
        Buckets always returned in order: 0-1h, 1-4h, 4-12h, 12h+
    """
    cause_clause = "AND o.cause = ?" if cause_code else ""
    sql = """
        SELECT
            CASE
                WHEN (o.resolved_at - s.scraped_at) < 3600  THEN '0-1h'
                WHEN (o.resolved_at - s.scraped_at) < 14400 THEN '1-4h'
                WHEN (o.resolved_at - s.scraped_at) < 43200 THEN '4-12h'
                ELSE '12h+'
            END AS bucket,
            COUNT(*) AS cnt
        FROM outages o
        JOIN snapshots s ON s.id = o.first_seen_snapshot_id
        WHERE s.scraped_at BETWEEN ? AND ?
          AND o.resolved_at IS NOT NULL
          {cause_clause}
        GROUP BY bucket
    """.format(cause_clause=cause_clause)
    params = (from_epoch, to_epoch, cause_code) if cause_code else (from_epoch, to_epoch)
    rows = {row[0]: row[1] for row in db.execute(sql, params).fetchall()}
    # Always return all four buckets in display order, defaulting missing to 0
    ordered = ["0-1h", "1-4h", "4-12h", "12h+"]
    return {"buckets": [{"label": b, "count": rows.get(b, 0)} for b in ordered]}
```

### Pattern 2: Daily Outage Counts Query (VIZN-01)

**What:** Returns one row per day in the requested range with outage count. Days that had scraped snapshots but zero outages must return count=0 (not null). Days where no snapshot was scraped at all must be absent from the result (so Cal-Heatmap treats them as null/missing).

**When to use:** Feed for Cal-Heatmap — the absence-vs-zero distinction is the core requirement.

**Key insight:** Query from `snapshots` (not `outages`) to establish which days were scraped, then LEFT JOIN outage counts. Days without a snapshot row simply don't appear in the result at all — Cal-Heatmap's `defaultValue: null` handles them visually.

```python
def daily_outage_counts(
    db: sqlite3.Connection,
    from_epoch: int,
    to_epoch: int,
    cause_code: str | None = None,
) -> dict:
    """Return per-day outage counts for days that had scraper activity.

    Days absent from the result had no scraper activity (downtime gaps).
    Days present with count=0 had scraper activity but zero new outages.

    Returns:
        {"days": [{"date": "YYYY-MM-DD", "count": int}, ...]}
    """
    cause_clause = "AND o.cause = ?" if cause_code else ""
    sql = """
        SELECT
            date(s.scraped_at, 'unixepoch') AS day,
            COUNT(DISTINCT o.fingerprint) AS cnt
        FROM snapshots s
        LEFT JOIN outages o
               ON o.first_seen_snapshot_id = s.id
               {cause_clause}
        WHERE s.scraped_at BETWEEN ? AND ?
        GROUP BY day
        ORDER BY day
    """.format(cause_clause=cause_clause)
    params = (cause_code, from_epoch, to_epoch) if cause_code else (from_epoch, to_epoch)
    rows = db.execute(sql, params).fetchall()
    return {"days": [{"date": row[0], "count": row[1]} for row in rows]}
```

**Note on parameter ordering:** When `cause_clause` is in the JOIN ON clause, the cause param comes before the WHERE params in the tuple. The planner must verify this SQL is correct — the `cause_clause` placement in LEFT JOIN ON vs WHERE affects NULL handling for zero-count days. Using `AND o.cause = ?` in the JOIN ON condition (not WHERE) ensures days with snapshots but no matching outages still appear with count=0.

### Pattern 3: Cal-Heatmap Initialization (VIZN-01)

**What:** Mount Cal-Heatmap on a `<div id="cal-heatmap">` container, feed it the daily counts API, use `defaultValue: null` so absent days are visually blank (scraper downtime).

**Example:**
```javascript
// Source: Cal-Heatmap v4 official docs (cal-heatmap.com/docs/getting-started/installation)
let calHeatmap = null;

function renderHeatmap(days) {
    if (calHeatmap) {
        calHeatmap.destroy();
    }
    calHeatmap = new CalHeatmap();
    calHeatmap.paint({
        itemSelector: '#cal-heatmap',
        range: 12,
        domain: { type: 'month' },
        subDomain: { type: 'day', width: 14, height: 14 },
        date: { start: new Date(new Date().getFullYear(), 0, 1) },  // Jan 1 this year
        data: {
            source: days,           // pre-fetched array
            type: 'json',
            x: 'date',
            y: 'count',
            defaultValue: null,     // absent days = scraper downtime (null = blank cell)
        },
        scale: {
            color: {
                scheme: 'Blues',
                type: 'sqrt',       // sqrt prevents single storm day washing out all others
                domain: [0, null],  // null upper bound = auto from data max
            },
        },
    });
}

async function loadHeatmap() {
    const params = getUrlParams();
    const fetchParams = new URLSearchParams();
    if (params.has('range')) fetchParams.set('range', params.get('range'));
    if (params.has('from'))  fetchParams.set('from', params.get('from'));
    if (params.has('to'))    fetchParams.set('to', params.get('to'));
    const causeVal = document.getElementById('cause-select').value;
    if (causeVal) fetchParams.set('cause', causeVal);

    const qs = fetchParams.toString() ? '?' + fetchParams.toString() : '';
    const resp = await fetch('/api/analytics/daily-counts' + qs);
    if (!resp.ok) return;
    const data = await resp.json();
    renderHeatmap(data.days || []);
}
```

### Pattern 4: Route Registration

Follow the established `routes.py` pattern — two new routes, same signature as existing analytics routes:

```python
@dashboard_bp.route("/api/analytics/duration-histogram")
def api_analytics_duration_histogram():
    try:
        from_epoch, to_epoch = epoch_range_from_params(request.args)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    cause = request.args.get("cause") or None
    db = get_db()
    return jsonify(duration_histogram(db, from_epoch, to_epoch, cause_code=cause))


@dashboard_bp.route("/api/analytics/daily-counts")
def api_analytics_daily_counts():
    try:
        from_epoch, to_epoch = epoch_range_from_params(request.args)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    cause = request.args.get("cause") or None
    db = get_db()
    return jsonify(daily_outage_counts(db, from_epoch, to_epoch, cause_code=cause))
```

### Anti-Patterns to Avoid

- **Calculating duration in Python after fetchall:** Calculate duration in SQL using `resolved_at - scraped_at`. Never pull all rows to Python just to compute buckets.
- **Putting scraper-downtime logic in the frontend:** Don't try to detect gaps in the frontend — use the query's absence-of-rows pattern so Cal-Heatmap's `defaultValue: null` handles it.
- **Using WHERE instead of JOIN ON for cause filter in daily_outage_counts:** Putting `AND o.cause = ?` in WHERE turns the LEFT JOIN into an INNER JOIN, making zero-outage days disappear.
- **Destroying cal-heatmap without checking instance:** Always guard `if (calHeatmap) calHeatmap.destroy()` before recreating.
- **Loading D3 after Cal-Heatmap:** D3 must be loaded before the Cal-Heatmap script tag.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Calendar date grid layout | Custom SVG/Canvas calendar | Cal-Heatmap 4.2.4 | Handles leap years, week alignment, month boundaries, navigation |
| Missing-vs-zero cell styling | CSS class logic on custom cells | Cal-Heatmap `defaultValue: null` | Library natively renders null and 0 with different visual states |
| Log/sqrt color scaling | Custom color interpolation | Cal-Heatmap `scale.color.type: 'sqrt'` + D3 color schemes | D3 provides all standard perceptual color scales |
| Histogram bar chart | Custom canvas drawing | Chart.js (already loaded) | Already in page; destroy-before-recreate pattern established |

**Key insight:** Cal-Heatmap's null/0 distinction is a first-class feature in v4 — absent data keys produce null-styled cells automatically via `defaultValue: null`. No custom handling needed.

## Common Pitfalls

### Pitfall 1: SQL CASE ordering and GROUP BY bucket name
**What goes wrong:** SQLite GROUP BY on a CASE alias returns rows in arbitrary order, not in the 0-1h/1-4h/4-12h/12h+ display order.
**Why it happens:** SQLite GROUP BY doesn't sort; ORDER BY on an alias sometimes has edge-case behavior.
**How to avoid:** Never rely on SQL ordering for the histogram buckets. Always materialize all four buckets in Python after the query using a fixed ordered list and `dict.get(bucket, 0)`.
**Warning signs:** Histogram bars appear in wrong order on first load.

### Pitfall 2: Cal-Heatmap CSS missing
**What goes wrong:** Heatmap cells render without borders/background, or the entire calendar layout breaks.
**Why it happens:** Cal-Heatmap requires its own CSS alongside the JS.
**How to avoid:** Include both the CSS link AND the script tag. The CSS filename on cdnjs for 4.2.4 needs verification — check `https://unpkg.com/cal-heatmap@4.2.4/dist/` for the exact filename.
**Warning signs:** Grid renders as a single line or unstyled squares.

### Pitfall 3: Cal-Heatmap domain.type auto-date-range
**What goes wrong:** Heatmap always shows the same 12-month window regardless of the dashboard date range filter.
**Why it happens:** Cal-Heatmap's `date.start` is set once at initialization; it doesn't automatically follow the `range/from/to` params.
**How to avoid:** Pass `date.start` dynamically based on the current filter's `from_epoch`. When the user changes the filter, call `loadHeatmap()` to destroy and recreate with updated start date. Alternatively, pass all days as the data source and let `range` span the full data window.
**Warning signs:** Heatmap shows wrong year after user changes date filter.

### Pitfall 4: D3 version conflict
**What goes wrong:** Cal-Heatmap silently fails to render if D3 is not available or the wrong major version is loaded.
**Why it happens:** Cal-Heatmap 4 requires D3 v6 or v7; older D3 breaks the internal API.
**How to avoid:** Use `https://cdn.jsdelivr.net/npm/d3@7/dist/d3.min.js` explicitly pinned to v7. Load D3 before Cal-Heatmap in the HTML.
**Warning signs:** `CalHeatmap is not a constructor` or `d3.scaleSequential is not a function` in the console.

### Pitfall 5: Ongoing outages in duration histogram
**What goes wrong:** Duration histogram includes ongoing (unresolved) outages with inflated current durations.
**Why it happens:** `resolved_at IS NULL` rows would produce `NULL - scraped_at = NULL` in SQL, which CASE treats as falling through to the ELSE (12h+) bucket in some SQLite versions, or are silently dropped.
**How to avoid:** Always add `AND o.resolved_at IS NOT NULL` in the WHERE clause. State clearly in the route/query docstring that ongoing outages are excluded.
**Warning signs:** 12h+ bucket count seems abnormally high.

### Pitfall 6: cause filter param ordering in daily_outage_counts
**What goes wrong:** Wrong values passed to SQLite parameters when cause filter is active.
**Why it happens:** If `cause_clause` is in JOIN ON, the `cause_code` param must come before `from_epoch/to_epoch` in the params tuple.
**How to avoid:** Write the params tuple to match exact left-to-right `?` placeholder order in the final SQL string. Add a unit test that seeds data and verifies the count with cause filtering active.
**Warning signs:** `sqlite3.ProgrammingError: Binding X has no name` or wrong results when cause filter is set.

## Code Examples

### Duration Histogram SQL (verified logic)
```sql
-- Source: project pattern (queries.py format_duration uses same resolved_at - scraped_at)
SELECT
    CASE
        WHEN (o.resolved_at - s.scraped_at) < 3600  THEN '0-1h'
        WHEN (o.resolved_at - s.scraped_at) < 14400 THEN '1-4h'
        WHEN (o.resolved_at - s.scraped_at) < 43200 THEN '4-12h'
        ELSE '12h+'
    END AS bucket,
    COUNT(*) AS cnt
FROM outages o
JOIN snapshots s ON s.id = o.first_seen_snapshot_id
WHERE s.scraped_at BETWEEN ? AND ?
  AND o.resolved_at IS NOT NULL
GROUP BY bucket
```

### Daily Counts SQL (absence-vs-zero pattern)
```sql
-- Source: project pattern (snapshots-first LEFT JOIN)
SELECT
    date(s.scraped_at, 'unixepoch') AS day,
    COUNT(DISTINCT o.fingerprint) AS cnt
FROM snapshots s
LEFT JOIN outages o ON o.first_seen_snapshot_id = s.id
WHERE s.scraped_at BETWEEN ? AND ?
GROUP BY day
ORDER BY day
```

### Cal-Heatmap v4 CDN tags
```html
<!-- Source: cal-heatmap.com/docs/getting-started/installation -->
<script src="https://cdn.jsdelivr.net/npm/d3@7/dist/d3.min.js"></script>
<link rel="stylesheet" href="https://unpkg.com/cal-heatmap/dist/cal-heatmap.css">
<script src="https://cdnjs.cloudflare.com/ajax/libs/cal-heatmap/4.2.4/cal-heatmap.min.js"></script>
```

### Cal-Heatmap sqrt scale config
```javascript
// Source: cal-heatmap.com/docs/options/scale
scale: {
    color: {
        scheme: 'Blues',   // d3-scale-chromatic scheme
        type: 'sqrt',      // sqrt prevents single outlier washing out rest
        domain: [0, null], // auto upper bound from data
    },
}
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Cal-Heatmap v3 `init()` | Cal-Heatmap v4 `paint()` | v4.0 release | v3 API is entirely different; all v3 docs/examples are invalid |
| Cal-Heatmap v3 string `subDomain` | v4 `subDomain: { type: 'day' }` | v4.0 | Must use object syntax, not plain string |
| Cal-Heatmap v3 `data` as URL string | v4 `data: { source, type, x, y }` | v4.0 | More expressive; supports pre-fetched arrays |

**Deprecated/outdated:**
- Cal-Heatmap v3.x: `cal.init({ subDomain: 'day', data: '/api/...' })` — completely replaced by v4 API
- All StackOverflow answers predating 2022 for cal-heatmap are v3 and inapplicable

## Open Questions

1. **Cal-Heatmap CSS exact filename at cdnjs 4.2.4**
   - What we know: cdnjs confirms 4.2.4 is the current version; unpkg serves `cal-heatmap.css` from `dist/`
   - What's unclear: Whether cdnjs 4.2.4 package includes a `.min.css` file alongside the JS
   - Recommendation: Wave 0 task should verify by fetching `https://unpkg.com/cal-heatmap@4.2.4/dist/` directory listing

2. **Cal-Heatmap `domain` upper color scale bound**
   - What we know: `domain: [0, null]` appears in examples for auto-max; not fully verified in official docs
   - What's unclear: Whether `null` is valid for the upper bound or if we need to pass the actual max count
   - Recommendation: Use `domain: [0, 50]` as a safe fallback, or compute max from API response before rendering

3. **COUNT(DISTINCT o.fingerprint) vs COUNT(*) in daily_outage_counts**
   - What we know: Multiple snapshots in a day can match the same outage via `first_seen_snapshot_id`
   - What's unclear: Whether a single day could have multiple snapshots that each first-see different outages (yes, likely) vs. whether same outage appears in multiple snapshots (no — `first_seen_snapshot_id` is unique per outage)
   - Recommendation: Use `COUNT(o.fingerprint)` — since LEFT JOIN is on `first_seen_snapshot_id`, each outage row will only join to exactly one snapshot, so DISTINCT is equivalent but COUNT alone is safer

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest (existing, pyproject.toml) |
| Config file | pyproject.toml (`[tool.pytest.ini_options]`) |
| Quick run command | `cd /Users/gduimovi/dev/hydroOttawa && uv run pytest tests/test_analytics_queries.py -x -q` |
| Full suite command | `cd /Users/gduimovi/dev/hydroOttawa && uv run pytest -x -q` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| ANLY-04 | `duration_histogram()` returns 4 buckets always | unit | `uv run pytest tests/test_analytics_queries.py::test_duration_histogram_shape -x` | Wave 0 |
| ANLY-04 | Buckets returned in display order (0-1h, 1-4h, 4-12h, 12h+) | unit | `uv run pytest tests/test_analytics_queries.py::test_duration_histogram_ordering -x` | Wave 0 |
| ANLY-04 | Ongoing outages (resolved_at IS NULL) excluded | unit | `uv run pytest tests/test_analytics_queries.py::test_duration_histogram_excludes_ongoing -x` | Wave 0 |
| ANLY-04 | Cause filter narrows histogram | unit | `uv run pytest tests/test_analytics_queries.py::test_duration_histogram_cause_filter -x` | Wave 0 |
| ANLY-04 | `/api/analytics/duration-histogram` returns 200 + correct shape | integration | `uv run pytest tests/test_analytics_routes.py::test_duration_histogram_route -x` | Wave 0 |
| VIZN-01 | `daily_outage_counts()` returns days with scraper activity only | unit | `uv run pytest tests/test_analytics_queries.py::test_daily_counts_excludes_gap_days -x` | Wave 0 |
| VIZN-01 | Days with scraper but zero outages return count=0 (not absent) | unit | `uv run pytest tests/test_analytics_queries.py::test_daily_counts_zero_outage_day -x` | Wave 0 |
| VIZN-01 | `/api/analytics/daily-counts` returns 200 + correct shape | integration | `uv run pytest tests/test_analytics_routes.py::test_daily_counts_route -x` | Wave 0 |

### Sampling Rate
- **Per task commit:** `uv run pytest tests/test_analytics_queries.py -x -q`
- **Per wave merge:** `uv run pytest -x -q`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `tests/test_analytics_queries.py` — extend with duration_histogram and daily_outage_counts tests (file exists, append new tests)
- [ ] `tests/test_analytics_routes.py` — add route tests for new endpoints (check if file exists; if not, create)

## Sources

### Primary (HIGH confidence)
- Cal-Heatmap official docs (cal-heatmap.com/docs/getting-started/installation) — CDN installation, basic initialization
- Cal-Heatmap official docs (cal-heatmap.com/docs/options/scale) — sqrt/log scale configuration, color schemes
- Cal-Heatmap official docs (cal-heatmap.com/docs/options/data) — defaultValue: null for missing data
- cdnjs API (api.cdnjs.com/libraries/cal-heatmap) — confirmed 4.2.4 is current version
- Project codebase (dashboard/queries.py) — confirmed `resolved_at` column, `scraped_at` epoch pattern, `format_duration` logic
- Project codebase (db/migrations/002_lifecycle.sql) — confirmed `resolved_at INTEGER` column exists
- Project STATE.md — locked decision: Cal-Heatmap 4.2.4 via CDN only

### Secondary (MEDIUM confidence)
- WebSearch results confirming Cal-Heatmap v4 `domain`/`subDomain` object syntax
- Cal-Heatmap v4 migration guide (cal-heatmap.com/docs/migrate_from_v3) — confirmed v3 API is obsolete

### Tertiary (LOW confidence)
- Cal-Heatmap `domain: [0, null]` upper bound auto-detection — seen in examples, not explicitly verified in official docs

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — versions confirmed via cdnjs API and official docs; project decision already locked
- Architecture: HIGH — follows exact patterns from existing Phase 5 code
- Pitfalls: HIGH — SQL behavior verified against project schema; Cal-Heatmap API verified against official docs
- Cal-Heatmap CSS filename on cdnjs: MEDIUM — unpkg serves it but exact cdnjs 4.2.4 CSS filename unconfirmed

**Research date:** 2026-03-12
**Valid until:** 2026-04-12 (Cal-Heatmap 4.x is stable; D3 v7 is stable)
