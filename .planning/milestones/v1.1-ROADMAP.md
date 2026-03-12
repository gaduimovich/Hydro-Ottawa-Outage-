# Roadmap: Hydro Ottawa Outage Tracker

## Milestones

- ✅ **v1.0 MVP** — Phases 1-3 (shipped 2026-03-11) | [archive](milestones/v1.0-ROADMAP.md)
- 🚧 **v1.1 Analytics** — Phases 4-8 (in progress)

## Phases

<details>
<summary>✅ v1.0 MVP (Phases 1-3) — SHIPPED 2026-03-11</summary>

- [x] Phase 1: Scraper Foundation (3/3 plans) — completed 2026-03-11
- [x] Phase 2: Data Lifecycle (2/2 plans) — completed 2026-03-11
- [x] Phase 3: Dashboard (2/2 plans) — completed 2026-03-11

</details>

### 🚧 v1.1 Analytics (In Progress)

**Milestone Goal:** Add analytics visualizations, granular filtering, and data export to the existing dashboard — turning the timeline into a historical analysis tool.

- [x] **Phase 4: Analytics Foundation** - Add analytics DB indexes, extend filter presets to sub-day granularity, scaffold analytics query module (completed 2026-03-12)
- [x] **Phase 5: Core Charts** - Deliver frequency, cause breakdown, and area rankings charts with cause category filter (completed 2026-03-12)
- [x] **Phase 6: Data Export** - Streaming CSV and JSON export endpoints, filter-aware (completed 2026-03-12)
- [x] **Phase 7: Deeper Analytics** - Duration histogram and calendar heatmap (new cal-heatmap library) (completed 2026-03-12)
- [x] **Phase 8: ETR Accuracy** - ETR accuracy chart with data quality validation and coverage rate indicator (completed 2026-03-12)

## Phase Details

### Phase 4: Analytics Foundation
**Goal**: Users can filter the dashboard with sub-day time presets and the backend is instrumented with analytics indexes ready for aggregation queries
**Depends on**: Phase 3 (v1.0 complete)
**Requirements**: FILT-01
**Success Criteria** (what must be TRUE):
  1. User can select 1hr, 6hr, 12hr, and 1d presets from the timeline filter — these work correctly alongside existing 7d/30d/90d/1y presets
  2. Existing date filter presets continue to work identically after the filter change (backward-compatible)
  3. SQLite analytics indexes on `cause`, `resolved_at`, and `etr_timestamp` exist and `EXPLAIN QUERY PLAN` shows index use on aggregation queries
  4. `dashboard/analytics_queries.py` module exists with stub functions and passing unit tests
**Plans:** 2/2 plans complete
Plans:
- [x] 04-01-PLAN.md — Sub-day filter presets and analytics indexes
- [x] 04-02-PLAN.md — Analytics query stubs and shape contract tests

### Phase 5: Core Charts
**Goal**: Users can view outage frequency over time, cause breakdown, and area rankings — and filter all three by cause category
**Depends on**: Phase 4
**Requirements**: ANLY-01, ANLY-02, ANLY-05, ANLY-06
**Success Criteria** (what must be TRUE):
  1. User sees an outage frequency bar chart (daily/weekly) on the analytics section of the dashboard
  2. User sees a horizontal bar chart of cause categories ranked by outage count
  3. User sees a horizontal bar chart of area/neighbourhood rankings by outage count
  4. User can select a cause category from a dropdown and all three charts update to show only that cause
  5. All charts have animations disabled and the API caps responses at 500 data points
**Plans:** 3/3 plans complete
Plans:
- [ ] 05-01-PLAN.md — Behavioral tests and real SQL aggregation queries
- [ ] 05-02-PLAN.md — Analytics API routes and integration tests
- [ ] 05-03-PLAN.md — Frontend analytics section with Chart.js charts

### Phase 6: Data Export
**Goal**: Users can download the currently filtered outage dataset as CSV or JSON without causing server OOM on large date ranges
**Depends on**: Phase 5
**Requirements**: EXPT-01, EXPT-02
**Success Criteria** (what must be TRUE):
  1. User can click an Export CSV button and receive a `.csv` file containing all outages matching the current filter state
  2. User can click an Export JSON button and receive a `.json` file containing all outages matching the current filter state
  3. Exports respect the active cause filter and date range — not just raw full-table dumps
  4. Export endpoints use `stream_with_context` streaming (never `fetchall()`) — server memory stays flat on large ranges
**Plans:** 2/2 plans complete
Plans:
- [ ] 06-01-PLAN.md — Streaming CSV/JSON export routes with TDD tests
- [ ] 06-02-PLAN.md — Export buttons in dashboard UI

### Phase 7: Deeper Analytics
**Goal**: Users can view outage duration distribution and a calendar heatmap of worst outage periods, with scraper-downtime gaps visually distinguished from zero-outage days
**Depends on**: Phase 5
**Requirements**: ANLY-04, VIZN-01
**Success Criteria** (what must be TRUE):
  1. User sees a bucketed bar chart (histogram) showing distribution of outage durations (e.g., 0-1h, 1-4h, 4-12h, 12h+)
  2. User sees a GitHub-style calendar heatmap where each cell represents one day colored by outage count
  3. Days with no scraper data are visually distinct from days with zero outages in the heatmap
  4. Heatmap uses log or sqrt color scale so a single storm day does not wash out all others
**Plans:** 2/2 plans complete
Plans:
- [ ] 07-01-PLAN.md — TDD backend queries and API routes for histogram and heatmap
- [ ] 07-02-PLAN.md — Frontend histogram chart and Cal-Heatmap calendar visualization

### Phase 8: ETR Accuracy
**Goal**: Users can view how accurately Hydro Ottawa's estimated restoration times compare to actual resolution times, with a data coverage rate shown so the chart is never silently misleading
**Depends on**: Phase 7
**Requirements**: ANLY-03
**Success Criteria** (what must be TRUE):
  1. User sees an ETR accuracy chart showing the distribution of ETR error (predicted minus actual) across resolved outages
  2. Chart displays a coverage rate ("N of M outages had a usable ETR") alongside the visualization
  3. If coverage is below 30%, the chart is replaced with a message explaining insufficient data rather than showing a misleading average
  4. The business rule for which ETR value to use when ETR changed across multiple snapshots is documented in code comments
**Plans:** 2/2 plans complete
Plans:
- [ ] 08-01-PLAN.md — TDD backend: etr_accuracy() query function and API route
- [ ] 08-02-PLAN.md — Frontend scatter chart with coverage guard and 2-column layout

## Progress

**Execution Order:** 4 -> 5 -> 6 -> 7 -> 8

| Phase | Milestone | Plans Complete | Status | Completed |
|-------|-----------|----------------|--------|-----------|
| 1. Scraper Foundation | v1.0 | 3/3 | Complete | 2026-03-11 |
| 2. Data Lifecycle | v1.0 | 2/2 | Complete | 2026-03-11 |
| 3. Dashboard | v1.0 | 2/2 | Complete | 2026-03-11 |
| 4. Analytics Foundation | 2/2 | Complete   | 2026-03-12 | - |
| 5. Core Charts | 3/3 | Complete   | 2026-03-12 | - |
| 6. Data Export | 1/2 | Complete    | 2026-03-12 | - |
| 7. Deeper Analytics | 2/2 | Complete   | 2026-03-12 | - |
| 8. ETR Accuracy | 2/2 | Complete   | 2026-03-12 | - |
