# Phase 8: ETR Accuracy - Context

**Gathered:** 2026-03-12
**Status:** Ready for planning

<domain>
## Phase Boundary

Users can view how accurately Hydro Ottawa's estimated restoration times compare to actual resolution times, with a data coverage rate shown so the chart is never silently misleading. This phase adds one new chart to the existing analytics section — no new pages or routes beyond the API endpoint.

</domain>

<decisions>
## Implementation Decisions

### Chart Type & Visualization
- Scatter plot: X-axis = predicted restoration time (hours from outage start), Y-axis = actual resolution time (hours from outage start)
- Dashed diagonal reference line where ETR = actual — points above the line mean restoration took longer than predicted
- Coverage rate displayed as subtitle under chart title: "Coverage: N of M outages (X%)"
- Chart placed side-by-side with the duration histogram (2-column row on desktop, stacked on mobile)

### ETR Selection Rule
- Use the last ETR (`etr_type = 'timestamp'`) from the most recent snapshot before `resolved_at` — represents Hydro Ottawa's final estimate
- Business rule documented in code comments (success criteria requirement)
- Info icon (?) tooltip next to chart title explaining "Uses last recorded ETR before resolution"
- Outages that never had any `etr_type` at all are excluded from the coverage denominator entirely — only outages that had at least one snapshot with any ETR type count

### Low-Coverage Behavior
- If coverage < 30%, replace chart with a text-only card (no chart placeholder)
- Encouraging tone: "ETR accuracy will appear here once more outages with estimated restoration times are recorded. Currently N of M."
- "Usable ETR" means `etr_type = 'timestamp'` specifically — `watching` and null do not count as usable
- 30% threshold hardcoded as constant

### Error Metric & Interaction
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

</decisions>

<specifics>
## Specific Ideas

No specific references — open to standard Chart.js scatter plot styling consistent with existing analytics charts.

</specifics>

<code_context>
## Existing Code Insights

### Reusable Assets
- `dashboard/analytics_queries.py`: Add new `etr_accuracy()` function following established pattern
- `epoch_range_from_params()`: Reuse for date range filtering
- `cause_filter_options()`: Already provides cause dropdown values
- Chart.js via CDN: Already loaded, scatter chart type available
- `formatEtr()` JS function in index.html: Existing ETR formatting logic

### Established Patterns
- `/api/analytics/*` endpoint pattern with `range` + optional `cause` params (Phase 5)
- Chart.js destroy-before-recreate pattern (Phase 5)
- `str.format()` with `cause_clause` placeholder for conditional SQL (Phase 5)
- `sqlite3.Row` row factory — query returns dicts

### Integration Points
- `dashboard/analytics_queries.py`: New `etr_accuracy()` function
- `dashboard/routes.py`: New `/api/analytics/etr-accuracy` endpoint
- `dashboard/templates/dashboard/index.html`: Add scatter chart in 2-column row with duration histogram
- `outage_snapshots` table: Query joins outages + outage_snapshots to get last ETR before resolution

### Data Reality
- Current DB: 13 resolved outages, all 13 have `etr_type = 'timestamp'` — coverage is 100%
- Some outages have multiple snapshots with different ETR values (up to 3 snapshots)
- ETR timestamps and resolved_at are both epoch integers — arithmetic is straightforward

</code_context>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 08-etr-accuracy*
*Context gathered: 2026-03-12*
