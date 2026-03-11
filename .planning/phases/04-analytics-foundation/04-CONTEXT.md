# Phase 4: Analytics Foundation - Context

**Gathered:** 2026-03-11
**Status:** Ready for planning

<domain>
## Phase Boundary

Add sub-day filter presets (1hr, 6hr, 12hr, 1d) to the existing dashboard timeline filter, create SQLite analytics indexes on `cause`, `resolved_at`, and `etr_timestamp`, and scaffold a `dashboard/analytics_queries.py` module with stub functions for Phase 5 consumption.

</domain>

<decisions>
## Implementation Decisions

### Analytics Query Stubs — Scope
- Stub only Phase 5 functions: `outage_frequency()`, `cause_breakdown()`, `area_rankings()`, `cause_filter_options()`
- Do NOT stub Phase 7-8 functions (duration distribution, heatmap, ETR accuracy) — their interfaces may change

### Analytics Query Stubs — Style
- Stubs return hardcoded sample data matching expected response shapes (not NotImplementedError)
- Unit tests verify the shape contract of returned data

### Analytics Query Stubs — API Pattern
- Follow same pattern as existing `queries.py`: functions take `(db: Connection, from_epoch: int, to_epoch: int, ...)` and return dicts
- No class-based pattern — stay consistent with codebase

### Frequency Aggregation
- `outage_frequency()` supports daily buckets only for now
- Weekly bucket support added in Phase 5 when building the chart toggle

### Cause Filtering
- `cause_filter_options(db)` queries distinct cause codes dynamically from the DB — no hardcoded list
- Cause code labels (e.g., "OH_TREE" → "Tree Contact") deferred to Phase 5 — requires DB audit first
- `cause_code` optional parameter added only to functions that need it: `outage_frequency()`, `cause_breakdown()`, `area_rankings()`
- `cause_filter_options()` does NOT take a cause_code param

### Area Rankings
- Stub uses raw lat/lng grid labels (e.g., "N45.4W75.7") for now
- Friendly area naming strategy deferred to Phase 5 UX decision

### Claude's Discretion
- Filter preset button placement and visual grouping (sub-day vs day+ presets)
- Default time range behavior (keep 7d default or change)
- Index creation strategy (migration script vs in-code CREATE INDEX IF NOT EXISTS)
- Sample data content in stubs (realistic shapes, exact values are flexible)

</decisions>

<specifics>
## Specific Ideas

No specific requirements — open to standard approaches for filter UI and index creation.

</specifics>

<code_context>
## Existing Code Insights

### Reusable Assets
- `dashboard/queries.py`: Established pattern for DB query functions — `analytics_queries.py` mirrors this
- `epoch_range_from_params()`: Parses range presets — needs extending with sub-day presets
- `_PRESET_DAYS` dict: Current presets (7d, 30d, 90d, 1y) — new presets use hours not days

### Established Patterns
- Flask `get_db()` via `flask.g` for per-request connections — analytics queries use same pattern
- `sqlite3.Row` row factory — analytics stubs return dicts consistent with this
- Tailwind CSS pill buttons for filter presets — sub-day presets follow same component pattern

### Integration Points
- `dashboard/queries.py` `_PRESET_DAYS` dict and `epoch_range_from_params()` — extend for 1hr/6hr/12hr/1d
- `dashboard/templates/dashboard/index.html` — add new preset buttons alongside existing ones
- `dashboard/routes.py` — no changes needed for filter presets (existing `/api/timeline` handles range param)
- New `dashboard/analytics_queries.py` module — imported by Phase 5 routes

</code_context>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 04-analytics-foundation*
*Context gathered: 2026-03-11*
