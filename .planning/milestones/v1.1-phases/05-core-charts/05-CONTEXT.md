# Phase 5: Core Charts - Context

**Gathered:** 2026-03-11
**Status:** Ready for planning

<domain>
## Phase Boundary

Three analytics charts (outage frequency, cause breakdown, area rankings) with a shared cause-category filter dropdown. All charts use the stub functions from Phase 4's `analytics_queries.py` — stubs are replaced with real SQL aggregation queries. Charts render in a new analytics section of the dashboard.

</domain>

<decisions>
## Implementation Decisions

### Cause Code Labels
- Display raw cause codes as-is (e.g. "SO_Repr", "SW_OP") — the dataset is small and codes are short enough to be readable
- NULL causes display as "Unknown"
- No human-readable mapping table — the cause vocabulary is tiny (2-3 codes currently) and may grow unpredictably as Kubra adds new codes
- If the vocabulary grows later, a mapping can be added in a future phase without breaking anything

### Area/Neighbourhood Naming
- Use rounded lat/lng grid labels (e.g. "45.39, -75.70") — the project doesn't have a district boundary dataset
- Keep it simple: the value is in the relative ranking, not the exact label
- Friendly neighbourhood names can be layered on later if a boundary dataset becomes available

### Chart Layout & Placement
- Charts go in a new analytics section below the existing timeline on the same page — no separate tab or route
- Section has a heading ("Analytics") and the cause filter dropdown at the top
- Three charts stacked vertically on mobile, 2+1 grid on desktop (frequency chart full-width top row, cause breakdown and area rankings side-by-side bottom row)
- Frequency chart is a vertical bar chart (daily buckets); cause breakdown and area rankings are horizontal bar charts

### Cause Filter Interaction
- Dropdown positioned at the top of the analytics section, next to the "Analytics" heading
- Default is "All causes" (no filter applied)
- Selecting a cause re-fetches all three charts with the `cause_code` parameter
- "All causes" option clears the filter — simple select element, no multi-select

### Chart Library
- Use Chart.js via CDN — lightweight, no build step, consistent with the project's CDN-only approach (Tailwind, Leaflet already loaded this way)
- Animations disabled per success criteria
- No tooltips beyond Chart.js defaults

### API Design
- Three new endpoints: `/api/analytics/frequency`, `/api/analytics/cause-breakdown`, `/api/analytics/area-rankings`
- All accept `range` (reuse `epoch_range_from_params`) and optional `cause` query param
- Responses capped at 500 data points per success criteria
- `/api/analytics/cause-options` endpoint returns the cause filter dropdown values (wraps existing `cause_filter_options()`)

### Claude's Discretion
- Chart colors and styling
- Exact responsive breakpoints for the 2+1 grid
- Loading states while charts fetch
- Empty state if no data in the selected range
- Whether frequency chart shows daily or weekly toggle (success criteria says "daily/weekly" — implementation detail)

</decisions>

<specifics>
## Specific Ideas

No specific requirements — open to standard approaches for chart styling and layout.

</specifics>

<code_context>
## Existing Code Insights

### Reusable Assets
- `dashboard/analytics_queries.py`: 4 stub functions with established signatures — replace stubs with real SQL, keep signatures identical
- `cause_filter_options()`: Already a real query — just needs an API endpoint wrapper
- `epoch_range_from_params()`: Reuse for analytics endpoints (same range/from/to param parsing)
- `get_db()`: Existing Flask `g`-based connection pattern

### Established Patterns
- CDN-only JS libraries (Tailwind, Leaflet) — Chart.js follows same pattern
- Tailwind CSS for all styling — charts section uses same utility classes
- Flask Blueprint with `/api/*` routes — analytics routes extend existing blueprint
- `sqlite3.Row` row factory — analytics queries return dicts

### Integration Points
- `dashboard/routes.py`: Add 4 new API routes (3 charts + cause options)
- `dashboard/templates/dashboard/index.html`: Add analytics section below timeline
- `dashboard/analytics_queries.py`: Replace 3 stubs with real SQL, keep `cause_filter_options` as-is

</code_context>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 05-core-charts*
*Context gathered: 2026-03-11*
