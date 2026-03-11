# Project Research Summary

**Project:** Hydro Ottawa Outage Tracker — v1.1 Analytics Milestone
**Domain:** Flask/SQLite analytics dashboard extension (historical outage data visualization)
**Researched:** 2026-03-11
**Confidence:** HIGH

## Executive Summary

The v1.1 milestone extends an already-shipped Flask/SQLite dashboard with analytics charts, deeper filtering, and data export. The project is not greenfield — v1.0 is in production with a working scraper, timeline view, Leaflet map, and URL-param-driven filter state. The research-confirmed approach is to extend the existing codebase minimally: one new Python file (`analytics_queries.py`) for aggregation SQL, 7 new routes added to the existing blueprint, and Chart.js (already loaded via CDN) plus one new library (Cal-Heatmap) for the frontend. No new services, no new databases, no new frameworks.

The recommended feature set breaks cleanly into two phases: a first phase delivering the high-value/low-cost charts (frequency, cause breakdown, area rankings, filters, export) using only Chart.js; a second phase delivering the visually distinctive and data-quality-sensitive charts (duration histogram, calendar heatmap, ETR accuracy). The ETR accuracy chart carries the most implementation risk because ETR data quality is uncertain — the chart must show coverage rate alongside the metric, or it produces silently incorrect averages via SQL `AVG()` ignoring NULLs.

The top architectural risk is missing indexes: analytics aggregation queries access columns (`cause`, `resolved_at`, `is_planned`) not covered by v1.0 indexes, which were designed for timeline pagination. Every analytics query must be verified with `EXPLAIN QUERY PLAN` before shipping. The second risk is Chart.js performance — animations must be disabled from the start and API responses must cap at 500 data points with server-side bucket-size selection based on date range. Both risks are easy to prevent upfront and expensive to retrofit.

## Key Findings

### Recommended Stack

The v1.0 stack (Python 3.12, Flask 3.1, httpx, APScheduler, SQLite stdlib, Chart.js 4.5.1 via CDN) requires no changes for v1.1. Two additions are needed: `cal-heatmap@4.2.4` (CDN, ~50KB, MIT) for the calendar heatmap — Chart.js has no native calendar support and the Chart.HeatMap plugin is discontinued — and no new Python packages. CSV export uses stdlib `csv` + `io.StringIO`. All analytics aggregation runs server-side in SQLite using `GROUP BY` with `strftime()` and `CASE WHEN` for duration bins.

**Core technologies:**
- Python 3.12 + Flask 3.1: web server and API layer — minimal, synchronous, right-sized for read-only historical queries
- SQLite (stdlib sqlite3): persistent storage — WAL mode allows concurrent scraper writes and Flask reads; v1.0 indexes do not cover analytics access patterns and must be extended
- Chart.js 4.5.1 (CDN): all chart rendering — bar, horizontal bar, scatter, histogram variants covered; no server-side image generation needed
- Cal-Heatmap 4.2.4 (CDN): calendar heatmap only — D3 bundled internally, no separate D3 script tag required
- APScheduler + httpx: scraper layer — unchanged from v1.0

### Expected Features

**Must have (table stakes):**
- Outage frequency chart (daily/weekly bar) — first thing users look for in any time-series analytics tool
- Cause breakdown (sorted horizontal bar) — "why do outages happen?" is the first analytical question
- Area rankings (top-N horizontal bar) — "which areas are worst?" is universal; location field already in DB
- Cause category filter (dropdown) — users immediately want to drill into one cause after seeing the breakdown
- Granular time presets (1hr, 6hr, 12hr, 1d, 3d) — existing 7d minimum is too coarse for storm-day review
- CSV export — power users and journalists expect raw data access; absence signals vendor lock-in
- JSON export — developers expect machine-readable output; parallel to CSV, negligible extra effort

**Should have (differentiators):**
- ETR accuracy chart (scatter/bar of error buckets) — novel; no public tool shows how accurate Hydro Ottawa's ETR estimates are; requires data quality validation before building
- Duration histogram (bucketed bar) — sets realistic expectations about outage length; not available anywhere else
- Calendar heatmap (GitHub-style day grid) — surfaces seasonal patterns; visually striking; familiar to technical users

**Defer (v1.2+):**
- Cause breakdown by area (cross-filter stacked bar) — requires sufficient data volume and sparse-data guards; builds on area rankings
- Real-time ETR alerts, predictive forecasting, animated replay timeline — explicitly out of scope per PROJECT.md

### Architecture Approach

The architecture is a thin extension of the existing Flask blueprint pattern: all new routes join the existing `dashboard_bp` in `routes.py`, all aggregation SQL lives in a new `analytics_queries.py` file (keeps `queries.py` regression-free), and the frontend adds chart `<canvas>` elements and fetch calls to the existing single-page `index.html`. Each analytics chart has its own `/api/analytics/<feature>` endpoint returning JSON; the browser fetches these in parallel after page load. Filter state continues to live in URL params, consistent with v1.0. Exports stream via Flask `stream_with_context` generators to avoid OOM on large date ranges.

**Major components:**
1. `dashboard/analytics_queries.py` (NEW) — all aggregation SQL: frequency series, area rankings, ETR accuracy, duration histogram, calendar heatmap, export row streaming
2. `dashboard/routes.py` (EXTEND) — 7 new routes: `/api/analytics/frequency`, `/api/analytics/area-rankings`, `/api/analytics/etr-accuracy`, `/api/analytics/duration-histogram`, `/api/analytics/calendar-heatmap`, `/api/export/outages.csv`, `/api/export/outages.json`
3. `dashboard/queries.py` (EXTEND) — convert `_PRESET_DAYS` to `_PRESET_SECONDS` with sub-day values; add optional `cause` param to timeline query
4. `dashboard/templates/dashboard/index.html` (EXTEND) — analytics section with chart canvases, cause `<select>`, granular preset buttons, Chart.js and Cal-Heatmap CDN tags

### Critical Pitfalls

1. **Aggregation queries without analytics indexes** — add `idx_outages_cause`, `idx_outages_resolved_at`, `idx_outage_snapshots_fp_etr` before shipping any analytics endpoint; run `EXPLAIN QUERY PLAN` on every new query; run `ANALYZE` after adding indexes
2. **ETR accuracy silently wrong when ETR is NULL or ETR-EXP** — `AVG()` ignores NULLs silently; always compute and display coverage rate ("N of M outages had usable ETR"); omit chart or show disclaimer if coverage is below 30%
3. **Chart.js browser lock with large datasets** — disable `animation: false` on all charts from day one; cap API responses at 500 points; choose bucket size server-side based on range (under 7d: hourly, 7–90d: daily, over 90d: weekly)
4. **CSV export OOM** — never call `fetchall()` in export endpoints; use `cursor.fetchmany(500)` inside a `stream_with_context` generator from the start
5. **Calendar heatmap: scraper downtime shown as zero-outage** — join calendar data against `snapshots` to distinguish "no outages" from "no scraper data"; use log/sqrt color scale to prevent a single storm day from washing out all others

## Implications for Roadmap

Based on research, suggested phase structure:

### Phase 1: Analytics Foundation and Filter Infrastructure
**Rationale:** The cause filter and granular presets are prerequisites for all charts to be filterable. The epoch preset extension (`_PRESET_SECONDS`) must be backward-compatible and tested before any new routes use it. Analytics indexes must exist before any aggregation query ships — adding them after is possible but risks silent performance degradation in production.
**Delivers:** Working cause filter, granular time presets (1hr–3d), analytics DB indexes, `analytics_queries.py` skeleton with unit tests
**Addresses:** Cause category filter, granular time presets (both P1 table stakes)
**Avoids:** Pitfall 6 (new routes breaking existing filter state), Pitfall 1 (missing indexes)

### Phase 2: Core Charts (Frequency, Cause Breakdown, Area Rankings)
**Rationale:** These three charts use Chart.js (already in stack), have low implementation complexity, answer the most common user questions, and have no data quality uncertainty. They should ship together as a coherent analytics section — a single deployment that transforms the dashboard from a timeline into an analytical tool.
**Delivers:** Frequency chart, cause breakdown chart, area rankings chart, analytics section in UI
**Addresses:** Frequency chart, cause breakdown, area rankings (all P1 table stakes)
**Avoids:** Pitfall 4 (Chart.js performance — animations off, 500-point cap), Pitfall 7 (area geographic inaccuracy — documented precision disclaimer required)

### Phase 3: Data Export (CSV and JSON)
**Rationale:** Export routes share the same filter infrastructure as charts but are architecturally independent (no Chart.js, no new SQL patterns). Shipping them after Phase 2 means the filter params are stable. Export is a P1 feature but sequenced here to avoid blocking chart delivery.
**Delivers:** `/api/export/outages.csv` and `/api/export/outages.json` with streaming responses, filter-aware
**Addresses:** CSV export, JSON export (P1 table stakes)
**Avoids:** Pitfall 5 (CSV export OOM — streaming from day one, not retrofitted)

### Phase 4: Deeper Analytics (Duration Histogram and Calendar Heatmap)
**Rationale:** Duration histogram has no new dependencies and delivers medium-value analytical insight. It belongs in the same deployment as the calendar heatmap because both require a stable analytics foundation. Cal-Heatmap is a new JS dependency and must be lazy-loaded (analytics page only). The scraper-downtime gap detection for the heatmap must be built before shipping — it cannot be deferred.
**Delivers:** Duration histogram, calendar heatmap with scraper-downtime gap detection, log-scale color normalization
**Addresses:** Duration histogram, calendar heatmap (P2 differentiators)
**Avoids:** Pitfall 3 (heatmap density extremes — scraper gap detection and log scale mandatory)

### Phase 5: ETR Accuracy Chart
**Rationale:** ETR accuracy is the highest-complexity, highest-uniqueness chart. It is sequenced last because it requires a data quality investigation (what fraction of outages have a usable ETR value?) before the chart can be built. If coverage is below 30%, the chart should not ship. This phase includes the business rule decision (which ETR value to use when ETR changed multiple times) and a dedicated test for each `etr_type` value.
**Delivers:** ETR accuracy scatter/bar chart with coverage rate indicator; data quality validation check; business rule documented
**Addresses:** ETR accuracy chart (P2 differentiator)
**Avoids:** Pitfall 2 (ETR NULL/ETR-EXP silent miscounting — coverage rate shown alongside chart)

### Phase Ordering Rationale

- Indexes and filter infrastructure come first because every downstream phase depends on them being correct and backward-compatible.
- Core charts (Phase 2) ship before export (Phase 3) because charts validate the filter architecture; export reuses that infrastructure.
- Calendar heatmap and duration histogram are grouped (Phase 4) because both are non-critical-path analytics additions that benefit from seeing Phase 2 charts stable in production first.
- ETR accuracy is last because it is the only feature with genuine data quality uncertainty that could result in a chart that exists but is misleading — that risk is unacceptable without upfront investigation.

### Research Flags

Phases likely needing deeper research during planning:
- **Phase 5 (ETR Accuracy):** Data quality of `etr_timestamp` column is uncertain from research alone — requires running a coverage query against the production `outages.db` before planning the chart implementation. Business rule (which ETR value when multiple snapshots have different ETR) needs an explicit decision before building.
- **Phase 4 (Calendar Heatmap):** Cal-Heatmap v4 CDN D3 bundling was inferred from architecture notes, not explicitly confirmed in documentation. Verify the CDN bundle is self-contained before building.

Phases with standard patterns (skip research-phase):
- **Phase 1 (Foundation):** Extending a Python dict and adding SQLite indexes are well-documented stdlib patterns.
- **Phase 2 (Core Charts):** Chart.js bar and horizontal bar charts are canonical, well-documented patterns with many examples.
- **Phase 3 (Export):** Flask streaming CSV with `stream_with_context` is documented in official Flask patterns docs.

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | All technologies verified from official sources; versions confirmed current as of research date; no speculative choices |
| Features | HIGH for chart type conventions; MEDIUM for ETR accuracy | Chart types are industry-standard; ETR data quality is a real unknown that research cannot resolve without production data |
| Architecture | HIGH | Based on direct codebase inspection of `dashboard/queries.py`, `routes.py`, `__init__.py`, and `db/schema.sql` — not inferred |
| Pitfalls | HIGH | SQLite/Flask/Chart.js pitfalls verified from official docs and community sources; ETR pitfalls derived from schema analysis |

**Overall confidence:** HIGH

### Gaps to Address

- **ETR data coverage:** Research cannot determine what fraction of historical outages have a usable `etr_timestamp`. Run `SELECT COUNT(*) FILTER (WHERE etr_timestamp IS NOT NULL), COUNT(*) FROM outages` before Phase 5 planning to determine if the ETR accuracy chart is viable.
- **Cause code vocabulary:** Kubra cause codes (e.g., "OH_TREE", "ANIMAL") need a human-readable mapping before the cause filter dropdown is built. Audit distinct `cause` values in the production DB and define label mappings.
- **Area label approach:** Research confirms coordinate precision is approximately 100m and neighbourhood names cannot be reliably derived. The exact labeling strategy (neutral grid labels vs. approximate district names) needs a UX decision before Phase 2 ships.

## Sources

### Primary (HIGH confidence)
- Direct codebase inspection (`dashboard/queries.py`, `routes.py`, `__init__.py`, `db/schema.sql`) — architecture, component boundaries, existing patterns
- [Chart.js performance docs](https://www.chartjs.org/docs/latest/general/performance.html) — `parsing: false`, `animation: false`, decimation plugin
- [Flask streaming patterns](https://flask.palletsprojects.com/en/stable/patterns/streaming/) — `stream_with_context`, generator response
- [SQLite WAL mode](https://sqlite.org/wal.html) — concurrent reads with scraper writes
- [httpx PyPI](https://pypi.org/project/httpx/) — version 0.28.1 confirmed
- [Flask releases](https://flask.palletsprojects.com/en/stable/changes/) — version 3.1.3 confirmed

### Secondary (MEDIUM confidence)
- [cal-heatmap npm](https://www.npmjs.com/package/cal-heatmap) — version 4.2.4, MIT license; D3 bundling inferred from v4 architecture
- [Chartwellinc — ETR accuracy importance](https://chartwellinc.com/blog/improving-etr-accuracy-leveraging-ai-and-addressing-key-challenges/) — customers expect ETR within 15 minutes
- [Luzmo — chart type best practices](https://www.luzmo.com/blog/chart-types) — horizontal bar for ranked categories
- Flask vs FastAPI 2025 comparison — FastAPI async advantage not relevant for read-only historical queries

### Tertiary (LOW confidence)
- Per-street geocoding feasibility — research confirms it is unreliable for this data; exact coarseness threshold for area grid cells needs empirical validation against production coordinates

---
*Research completed: 2026-03-11*
*Ready for roadmap: yes*
