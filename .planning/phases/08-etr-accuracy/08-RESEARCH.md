# Phase 8: ETR Accuracy - Research

**Researched:** 2026-03-12
**Domain:** SQLite analytics query + Chart.js scatter plot + low-coverage guard logic
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**Chart Type & Visualization**
- Scatter plot: X-axis = predicted restoration time (hours from outage start), Y-axis = actual resolution time (hours from outage start)
- Dashed diagonal reference line where ETR = actual — points above the line mean restoration took longer than predicted
- Coverage rate displayed as subtitle under chart title: "Coverage: N of M outages (X%)"
- Chart placed side-by-side with the duration histogram (2-column row on desktop, stacked on mobile)

**ETR Selection Rule**
- Use the last ETR (`etr_type = 'timestamp'`) from the most recent snapshot before `resolved_at` — represents Hydro Ottawa's final estimate
- Business rule documented in code comments (success criteria requirement)
- Info icon (?) tooltip next to chart title explaining "Uses last recorded ETR before resolution"
- Outages that never had any `etr_type` at all are excluded from the coverage denominator entirely — only outages that had at least one snapshot with any ETR type count

**Low-Coverage Behavior**
- If coverage < 30%, replace chart with a text-only card (no chart placeholder)
- Encouraging tone: "ETR accuracy will appear here once more outages with estimated restoration times are recorded. Currently N of M."
- "Usable ETR" means `etr_type = 'timestamp'` specifically — `watching` and null do not count as usable
- 30% threshold hardcoded as constant

**Error Metric & Interaction**
- Both axes in hours (fractional for sub-hour values, e.g., 1.5h)
- Hover tooltip shows: cause, date, predicted vs actual hours, error magnitude
- Chart responds to existing cause filter dropdown — selecting a cause re-fetches ETR accuracy for just that cause, consistent with other analytics charts
- Chart also responds to date range filter (reuse `epoch_range_from_params`)

### Claude's Discretion
- Dot color and size styling
- Exact tooltip formatting
- Info icon styling
- Responsive breakpoints for the 2-column layout
- Empty state when filter returns zero results (distinct from low-coverage state)

### Deferred Ideas (OUT OF SCOPE)
None — discussion stayed within phase scope
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| ANLY-03 | User can view ETR accuracy analytics (predicted vs actual resolution time) | SQL pattern verified against live DB; Chart.js scatter confirmed available via existing CDN load; coverage guard logic designed |
</phase_requirements>

---

## Summary

Phase 8 adds a single scatter plot to the analytics section showing predicted ETR (hours from outage start) vs actual resolution time (hours from outage start) for resolved outages. The core complexity is the SQL query that selects the "last valid ETR before resolution" per outage and the coverage guard that replaces the chart with a text card when fewer than 30% of eligible outages have a usable ETR.

All infrastructure is already in place: Chart.js 4 loaded via CDN, `epoch_range_from_params` for date range filtering, the `/api/analytics/*` route pattern, and the `analytics_queries.py` module-function pattern. This phase is pure extension — one new query function, one new route, one new HTML block.

**Primary recommendation:** Follow the `duration_histogram` pattern exactly for the backend, and follow the `loadHistogram()` JS pattern for the frontend, adapting for scatter type and the low-coverage branching.

---

## Standard Stack

### Core (already in project — no new installs)
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| Chart.js | 4.x (CDN) | Scatter chart rendering | Already loaded; scatter type built-in |
| SQLite (via Python `sqlite3`) | stdlib | ETR/resolved_at join query | Project-wide DB layer |
| Flask | project version | New `/api/analytics/etr-accuracy` route | Established route blueprint |

### No New Dependencies
This phase requires zero new packages. Chart.js scatter is a built-in chart type. All Python logic uses stdlib `sqlite3`.

---

## Architecture Patterns

### Established Pattern: analytics_queries.py function
Every analytics query follows this exact structure (verified in source):

```python
# Source: dashboard/analytics_queries.py (duration_histogram, daily_outage_counts)
def etr_accuracy(
    db: sqlite3.Connection,
    from_epoch: int,
    to_epoch: int,
    cause_code: str | None = None,
) -> dict:
    cause_clause = "AND o.cause = ?" if cause_code else ""
    sql = """...""".format(cause_clause=cause_clause)
    params = (from_epoch, to_epoch, cause_code) if cause_code else (from_epoch, to_epoch)
    rows = db.execute(sql, params).fetchall()
    return { ... }
```

### Established Pattern: analytics API route
```python
# Source: dashboard/routes.py (api_analytics_duration_histogram)
@dashboard_bp.route("/api/analytics/etr-accuracy")
def api_analytics_etr_accuracy():
    try:
        from_epoch, to_epoch = epoch_range_from_params(request.args)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    cause = request.args.get("cause") or None
    db = get_db()
    return jsonify(etr_accuracy(db, from_epoch, to_epoch, cause_code=cause))
```

### Established Pattern: JS chart load function
```javascript
// Source: dashboard/templates/dashboard/index.html (loadHistogram)
async function loadEtrAccuracy() {
  const params = getUrlParams();
  const causeVal = document.getElementById('cause-select').value;
  const fetchParams = new URLSearchParams();
  if (params.has('range')) fetchParams.set('range', params.get('range'));
  if (params.has('from'))  fetchParams.set('from', params.get('from'));
  if (params.has('to'))    fetchParams.set('to', params.get('to'));
  if (causeVal) fetchParams.set('cause', encodeURIComponent(causeVal));
  const qs = fetchParams.toString() ? '?' + fetchParams.toString() : '';
  // ... fetch, branch on coverage, destroy-before-recreate
}
```

### Recommended Project Structure (additions only)
```
dashboard/
├── analytics_queries.py    # Add etr_accuracy() function
├── routes.py               # Add /api/analytics/etr-accuracy route + import
└── templates/dashboard/
    └── index.html          # Add scatter canvas + low-coverage card + loadEtrAccuracy()
```

---

## The Core SQL Query

This is the most important design decision in the phase. Verified to work against live DB.

### ETR Selection: Last timestamp ETR in last snapshot before resolved_at

```sql
-- Business rule: use the last etr_type='timestamp' snapshot scraped
-- before or at resolved_at. This is Hydro Ottawa's final estimate.
-- Documented here per success criteria requirement.
SELECT
    o.fingerprint,
    o.cause,
    o.resolved_at,
    os_etr.etr_timestamp,
    s_first.scraped_at AS outage_start_epoch,
    ROUND((os_etr.etr_timestamp - s_first.scraped_at) / 3600.0, 2) AS predicted_hours,
    ROUND((o.resolved_at         - s_first.scraped_at) / 3600.0, 2) AS actual_hours
FROM outages o
JOIN snapshots s_first ON s_first.id = o.first_seen_snapshot_id
JOIN outage_snapshots os_etr
     ON  os_etr.fingerprint  = o.fingerprint
     AND os_etr.snapshot_id  = (
           -- Last snapshot with a usable ETR that was scraped before resolution
           SELECT MAX(os_inner.snapshot_id)
           FROM outage_snapshots os_inner
           JOIN snapshots s_inner ON s_inner.id = os_inner.snapshot_id
           WHERE os_inner.fingerprint = o.fingerprint
             AND os_inner.etr_type    = 'timestamp'
             AND s_inner.scraped_at  <= o.resolved_at
     )
WHERE o.resolved_at IS NOT NULL
  AND s_first.scraped_at BETWEEN ? AND ?
  {cause_clause}
```

Key points:
- `s_first.scraped_at` is used as "outage start" (epoch integer, reliable)
- `o.resolved_at` is already an epoch integer
- `os_etr.etr_timestamp` is already an epoch integer
- Hours are fractional floats (e.g., `1.5` for 90 minutes)
- The correlated subquery picks `MAX(snapshot_id)` as proxy for "most recent snapshot" — this is consistent with the export query pattern already in routes.py

### Coverage Numerator and Denominator

Two separate counts needed:
- **Denominator (M):** resolved outages in range that had at least one snapshot with any non-null `etr_type`
- **Numerator (N):** resolved outages in range that had at least one snapshot with `etr_type = 'timestamp'`

```sql
-- Denominator: had any etr_type
SELECT COUNT(DISTINCT o.fingerprint)
FROM outages o
JOIN snapshots s ON s.id = o.first_seen_snapshot_id
JOIN outage_snapshots os ON os.fingerprint = o.fingerprint
WHERE o.resolved_at IS NOT NULL
  AND s.scraped_at BETWEEN ? AND ?
  AND os.etr_type IS NOT NULL
  {cause_clause}

-- Numerator: had usable (timestamp) etr
SELECT COUNT(DISTINCT o.fingerprint)
FROM outages o
JOIN snapshots s ON s.id = o.first_seen_snapshot_id
JOIN outage_snapshots os ON os.fingerprint = o.fingerprint
WHERE o.resolved_at IS NOT NULL
  AND s.scraped_at BETWEEN ? AND ?
  AND os.etr_type = 'timestamp'
  {cause_clause}
```

### Return Shape

```python
{
  "coverage": {"n": 8, "m": 8, "pct": 100.0},
  "points": [
    {
      "fingerprint": "3fdbf...",
      "cause": "OH_TREE",
      "date": "2026-01-15",       # date(resolved_at, 'unixepoch')
      "predicted_hours": 7.85,
      "actual_hours": 0.5,
      "error_hours": 7.35         # predicted - actual
    },
    ...
  ]
}
```

The `coverage.pct < 30` check is done in the route or in the JS. Recommend doing it in the JS (consistent with where empty-state logic lives for other charts), since the API returns raw data and the consumer decides presentation.

---

## Chart.js Scatter Configuration

Chart.js 4 scatter chart is built-in. The reference diagonal line requires a custom dataset or Chart.js annotation plugin.

### Option A: Reference line as a second dataset (no extra plugin needed)
Add a second dataset with `type: 'line'` containing two points `[{x: 0, y: 0}, {x: maxVal, y: maxVal}]`. Set `pointRadius: 0`, `borderDash: [6, 4]`. This is the zero-dependency approach.

### Option B: chartjs-plugin-annotation
Would require a new CDN script tag. Not recommended — adds a dependency for a single decorative line.

**Use Option A.**

```javascript
// Source: Chart.js 4 docs — scatter with reference line as line dataset
charts.etrAccuracy?.destroy();
charts.etrAccuracy = new Chart(document.getElementById('etr-accuracy-chart'), {
  type: 'scatter',
  data: {
    datasets: [
      {
        label: 'Outages',
        data: points.map(p => ({ x: p.predicted_hours, y: p.actual_hours, meta: p })),
        pointRadius: 5,
        pointHoverRadius: 7,
        backgroundColor: 'rgba(99, 102, 241, 0.7)',  // indigo — discretionary
      },
      {
        // Reference line: ETR = actual (perfect prediction)
        type: 'line',
        label: 'ETR = Actual',
        data: [{ x: 0, y: 0 }, { x: maxVal, y: maxVal }],
        borderColor: 'rgba(100, 116, 139, 0.5)',  // slate-500
        borderDash: [6, 4],
        pointRadius: 0,
        tension: 0,
      }
    ]
  },
  options: {
    animation: false,
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { display: false },
      tooltip: {
        callbacks: {
          label: (ctx) => {
            if (ctx.datasetIndex === 1) return null;  // hide ref line tooltip
            const p = ctx.raw.meta;
            return [
              `Cause: ${p.cause || 'Unknown'}`,
              `Date: ${p.date}`,
              `Predicted: ${p.predicted_hours}h`,
              `Actual: ${p.actual_hours}h`,
              `Error: ${p.error_hours}h`,
            ];
          }
        }
      }
    },
    scales: {
      x: { title: { display: true, text: 'Predicted (hours)' }, beginAtZero: true },
      y: { title: { display: true, text: 'Actual (hours)' }, beginAtZero: true },
    }
  }
});
```

Note: `maxVal` for the reference line should be `Math.ceil(Math.max(...points.map(p => Math.max(p.predicted_hours, p.actual_hours))))` or a fixed generous bound like 24.

---

## HTML Structure

### 2-column row with duration histogram
The histogram is currently rendered in its own full-width `<div>` block. Per the decision, convert it to a 2-column grid:

```html
<!-- 2-column row: duration histogram + ETR accuracy -->
<div class="grid grid-cols-1 md:grid-cols-2 gap-6 mt-6">
  <!-- Duration histogram (moved from full-width) -->
  <div class="bg-white dark:bg-slate-800 rounded-xl shadow p-4">
    <h3 class="text-sm font-semibold text-slate-700 dark:text-slate-300 mb-3">Duration Distribution</h3>
    <div class="relative h-64"><canvas id="duration-histogram-chart"></canvas></div>
  </div>

  <!-- ETR accuracy scatter -->
  <div class="bg-white dark:bg-slate-800 rounded-xl shadow p-4">
    <div class="flex items-center gap-1 mb-1">
      <h3 class="text-sm font-semibold text-slate-700 dark:text-slate-300">ETR Accuracy</h3>
      <!-- Info icon — styling at discretion -->
      <span title="Uses last recorded ETR before resolution" class="cursor-help text-slate-400 text-xs">(?)</span>
    </div>
    <!-- Coverage subtitle injected by JS: "Coverage: 8 of 8 (100%)" -->
    <p id="etr-coverage-text" class="text-xs text-slate-500 dark:text-slate-400 mb-2"></p>
    <!-- Chart canvas — hidden when coverage < 30% -->
    <div id="etr-accuracy-container" class="relative h-64">
      <canvas id="etr-accuracy-chart"></canvas>
    </div>
    <!-- Low-coverage message — hidden when coverage >= 30% -->
    <div id="etr-low-coverage" class="hidden text-sm text-slate-500 dark:text-slate-400 py-8 text-center"></div>
  </div>
</div>
```

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Reference diagonal line | Custom canvas drawing | Second `type: 'line'` dataset in Chart.js | Chart.js mixed-type datasets handle this natively |
| Date range parsing | New param parsing | `epoch_range_from_params()` | Already tested, handles all presets + custom |
| Cause filter integration | New dropdown | Reuse `cause-select` element + existing `encodeURIComponent(causeVal)` pattern | Identical to all other analytics charts |
| ETR timestamp formatting | New formatter | Reference `formatEtr()` exists but not needed here — hours are already numeric | Hours computed in SQL, no string parsing needed |

---

## Common Pitfalls

### Pitfall 1: Using `s.scraped_at` instead of `outage start_time` for X-axis base
**What goes wrong:** `start_time` is a TEXT field (ISO format), not an epoch integer. Using it requires `strftime('%s', start_time)` and may produce NULL for non-standard formats.
**How to avoid:** Use `s_first.scraped_at` (the epoch of the first snapshot that captured the outage) as the outage start epoch — consistent with how `duration_histogram` computes duration.

### Pitfall 2: Coverage denominator including outages with no ETR snapshots at all
**What goes wrong:** Including all resolved outages in the denominator makes coverage look artificially low.
**How to avoid:** Denominator is only outages that had at least one snapshot with a non-null `etr_type`. Outages with no ETR data at all are excluded entirely (per locked decision).

### Pitfall 3: Correlated subquery selecting wrong snapshot when ETR changed
**What goes wrong:** `MAX(snapshot_id)` picks the latest snapshot that has `etr_type = 'timestamp'` AND was scraped before `resolved_at`. If no such snapshot exists (ETR was set after resolution, which shouldn't happen), the outage drops from results naturally via JOIN.
**How to avoid:** The `s_inner.scraped_at <= o.resolved_at` guard handles this correctly.

### Pitfall 4: Low-coverage state vs zero-results state
**What goes wrong:** If filters return 0 outages (M=0), division by zero in coverage pct calculation.
**How to avoid:** Check `m === 0` before computing pct. Show empty state ("No resolved outages in this range") rather than low-coverage message.

### Pitfall 5: Reference line max value too small
**What goes wrong:** If a point has actual/predicted hours > maxVal, the reference line doesn't extend to it and the chart looks wrong.
**How to avoid:** Compute `maxVal` dynamically from the data points. Add a small buffer (e.g., `maxVal * 1.1`).

### Pitfall 6: Histogram currently full-width — moving it to 2-column changes layout
**What goes wrong:** The histogram canvas div currently has its own wrapper with `mt-6`. Wrapping both in a grid changes its container width, which may affect Chart.js sizing.
**How to avoid:** Chart.js with `responsive: true` and `maintainAspectRatio: false` re-renders correctly when container changes. Existing histogram options already have both set.

---

## Code Examples

### Full ETR accuracy query function skeleton
```python
# Source: analytics_queries.py pattern (duration_histogram)
ETR_ACCURACY_THRESHOLD = 0.30  # 30% minimum coverage

def etr_accuracy(
    db: sqlite3.Connection,
    from_epoch: int,
    to_epoch: int,
    cause_code: str | None = None,
) -> dict:
    """Return ETR accuracy data points and coverage rate for resolved outages.

    ETR Selection Rule: Uses the last etr_type='timestamp' snapshot scraped
    before or at resolved_at. This represents Hydro Ottawa's final estimate
    at the time the outage was resolved. Outages with no etr_type snapshots
    at all are excluded from the denominator.

    Args:
        db:         Open SQLite connection.
        from_epoch: Start of range, inclusive (Unix epoch seconds).
        to_epoch:   End of range, inclusive (Unix epoch seconds).
        cause_code: Optional cause code to filter by.

    Returns:
        {
          "coverage": {"n": int, "m": int, "pct": float},
          "points": [{"fingerprint": str, "cause": str|None, "date": str,
                      "predicted_hours": float, "actual_hours": float,
                      "error_hours": float}, ...]
        }
    """
    cause_clause = "AND o.cause = ?" if cause_code else ""
    params = (from_epoch, to_epoch, cause_code) if cause_code else (from_epoch, to_epoch)

    # ... denominator query, numerator query, points query
    return {
        "coverage": {"n": n, "m": m, "pct": round(n / m * 100, 1) if m else 0.0},
        "points": [...]
    }
```

---

## State of the Art

| Old Approach | Current Approach | Impact |
|--------------|------------------|--------|
| chartjs-plugin-annotation for reference lines | Second `type: 'line'` dataset | No extra CDN dependency |
| All resolved outages in denominator | Only those with any ETR snapshot | Honest coverage metric |

---

## Open Questions

1. **`start_time` TEXT vs `s_first.scraped_at` epoch**
   - What we know: `start_time` is verbatim from Kubra (TEXT), `s_first.scraped_at` is epoch integer
   - What's unclear: Whether `start_time` reliably parses via `strftime('%s', start_time)` for all rows
   - Recommendation: Use `s_first.scraped_at` to avoid any TEXT epoch conversion risk — consistent with `duration_histogram`

2. **`snapshot_id` as proxy for recency**
   - What we know: Existing export query uses `MAX(snapshot_id)` as "latest snapshot" proxy
   - What's unclear: Whether snapshot IDs are strictly monotonically increasing with time
   - Recommendation: Use `MAX(snapshot_id)` to stay consistent with established export pattern; if snapshots table ever has out-of-order IDs, a `MAX(scraped_at)` subquery would be more correct but is not currently needed

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest (via `uv run pytest`) |
| Config file | `tests/` directory, `conftest.py` present |
| Quick run command | `uv run pytest tests/test_analytics_queries.py -x -q` |
| Full suite command | `uv run pytest -x -q` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| ANLY-03 | `etr_accuracy()` returns correct shape with points and coverage dict | unit | `uv run pytest tests/test_analytics_queries.py -k etr -x` | ❌ Wave 0 |
| ANLY-03 | Coverage pct computed correctly (n/m * 100) | unit | `uv run pytest tests/test_analytics_queries.py -k etr -x` | ❌ Wave 0 |
| ANLY-03 | Low-coverage returns empty points list with coverage data | unit | `uv run pytest tests/test_analytics_queries.py -k etr -x` | ❌ Wave 0 |
| ANLY-03 | `/api/analytics/etr-accuracy` returns 200 with correct shape | integration | `uv run pytest tests/test_analytics_routes.py -k etr -x` | ❌ Wave 0 |
| ANLY-03 | Cause filter param filters points correctly | unit | `uv run pytest tests/test_analytics_queries.py -k etr -x` | ❌ Wave 0 |

### Sampling Rate
- **Per task commit:** `uv run pytest tests/test_analytics_queries.py -x -q`
- **Per wave merge:** `uv run pytest -x -q`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `tests/test_analytics_queries.py` — add `etr_accuracy` test cases (file exists, add to it)
- [ ] `tests/test_analytics_routes.py` — add `/api/analytics/etr-accuracy` route test (file exists, add to it)

*(Existing test infrastructure covers all other needs — only new test cases required, not new files)*

---

## Sources

### Primary (HIGH confidence)
- Live DB inspection — schema verified, query prototype run against 8 resolved outages, all 8 have `etr_type = 'timestamp'`
- `dashboard/analytics_queries.py` — established function pattern confirmed by direct reading
- `dashboard/routes.py` — established route pattern confirmed by direct reading
- `dashboard/templates/dashboard/index.html` — Chart.js 4 CDN confirmed, `loadHistogram()` pattern confirmed, scatter type available as built-in

### Secondary (MEDIUM confidence)
- Chart.js 4 scatter + mixed-type datasets (second `line` dataset for reference line) — standard Chart.js 4 capability, no plugin needed

### Tertiary (LOW confidence)
- None

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — no new dependencies, all confirmed in existing code
- Architecture: HIGH — direct inspection of existing patterns, live SQL verification
- Pitfalls: HIGH — identified from code inspection and DB query results
- SQL query: HIGH — prototype executed against live DB, returned correct results

**Research date:** 2026-03-12
**Valid until:** 2026-04-12 (stable stack, no fast-moving dependencies)
