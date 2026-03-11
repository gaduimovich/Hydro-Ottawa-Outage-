# Feature Research

**Domain:** Utility outage historical tracking and analysis dashboard
**Researched:** 2026-03-11
**Confidence:** HIGH for chart type conventions (industry-standard patterns); MEDIUM for ETR accuracy implementation (data quality risk); MEDIUM for Cal-Heatmap integration (library is actively maintained but new to stack)

---

## v1.0 Features (Already Shipped — Reference Only)

The following are already built and in production. Listed for dependency reference only.

- Chronological outage timeline with date filtering (7d, 30d, 90d, 1y, custom)
- Outage detail panels (cause, crew status, ETR, duration, location, customers)
- Leaflet map views, dark mode, data freshness indicator
- Planned vs unplanned visual distinction
- URL query params drive filter state (shareable URLs)

---

## v1.1 Analytics — New Feature Landscape

### Table Stakes (Users Expect These)

Features users assume exist in any analytics dashboard. Missing these makes the product feel like a raw data dump rather than an analytical tool.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Outage frequency chart (daily/weekly bar) | Any time-series analytics tool shows event counts over time; first thing users look for | LOW | Vertical bar chart; Chart.js already in stack; aggregate by day or week in SQL GROUP BY; filterable by active cause/date filters |
| Cause breakdown (sorted horizontal bar) | "Why do outages happen?" is the first analytical question; standard in every operational dashboard | LOW | Horizontal sorted bar is best practice for ranked categories with text labels; limit to top 6-8 causes or group remainder as "Other"; Pareto variant (cumulative %) adds insight at low cost |
| Area/neighbourhood rankings (top-N) | "Which areas are worst?" is universal; users expect to see their neighbourhood in a list | MEDIUM | Sorted horizontal bar of top-10-15 areas by outage count; secondary sort by customer-hours lost; requires grouping by existing location field from Kubra data |
| Cause category filter (dropdown/button) | Once cause breakdown is visible, users immediately want to drill into one cause across all charts | LOW | Extends existing URL-param filter pattern already in v1.0; no new filter architecture; dropdown or button group UI |
| Granular time presets (1hr, 6hr, 12hr, 1d, 3d) | Existing 7d minimum is too coarse for reviewing a storm that happened this morning | LOW | Extend existing preset button strip; same URL param, new values; no backend changes needed |
| CSV export | Power users and journalists expect raw data access; absence of export feels like vendor lock-in | LOW | Flask route returning CSV from same SQL query as timeline; Python `csv` module or pandas; should respect all active filters |
| JSON export | Developers and analysts expect machine-readable output alongside CSV | LOW | Parallel to CSV route; same query, different content-type and serialization |

### Differentiators (Competitive Advantage)

Features that go beyond what Kubra's live map provides. Kubra shows now; this dashboard shows history and patterns. These are novel because historical snapshots are required — nothing Kubra offers publicly surfaces this.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| ETR accuracy chart (predicted vs actual) | No public tool shows how accurate Hydro Ottawa's ETR estimates are; unique to having timestamped historical snapshots | HIGH | Match ETR-at-first-report against actual resolved timestamp; display as scatter plot (each dot = one outage, x=predicted duration, y=actual duration) or as bar chart of error buckets (resolved early / on-time / late / much-late); requires clear business rule for ETR value to use (see Pitfalls); cause-filterable |
| Outage duration histogram | Shows whether outages cluster in short bursts or multi-hour events; sets realistic expectations; not available anywhere | MEDIUM | X-axis = duration buckets (0–30min, 30min–1hr, 1–2hr, 2–4hr, 4–8hr, 8hr+); Y-axis = outage count; Chart.js bar type with explicit bucket labels; filterable by cause category |
| Calendar heatmap (worst outage periods) | Visually surfaces seasonal and storm-driven patterns across months; high-impact at a glance; GitHub-contribution-graph style familiar to technical users | MEDIUM | Cal-Heatmap JS library (Chart.js has no native calendar support; Chart.HeatMap plugin is discontinued); one cell per day; color intensity = outage count or total customers affected; sequential color scale (light → deep red); hover tooltip showing date, count, customers |
| Cause breakdown by area (cross-filter) | "Which areas suffer most from equipment failures vs storms?" is actionable for infrastructure advocacy; genuinely novel | HIGH | Grouped or stacked horizontal bar; top-5 areas × top-5 causes; requires sufficient data density per area to avoid misleading sparse cells; gate behind minimum-data guard |

### Anti-Features (Commonly Requested, Often Problematic)

| Feature | Why Requested | Why Problematic | Alternative |
|---------|---------------|-----------------|-------------|
| Real-time ETR accuracy alerts | "Notify me when ETR slips" seems operationally useful | Requires WebSocket/SSE or push notifications — out of scope per PROJECT.md; adds auth and notification infrastructure | Show ETR accuracy historically on analytics page; users reload to check current state |
| Predictive outage forecasting | Users see seasonal patterns and want predictions | Insufficient data history for reliable ML; misleading predictions damage trust; explicitly out of scope per PROJECT.md | Show historical frequency patterns clearly; let users draw their own conclusions |
| Per-street or address-level rankings | Users want their specific street in the rankings | Kubra data is approximate lat/lng; address geocoding is unreliable, costly, and would misrepresent data precision | Neighbourhood/area-level granularity is honest about what the data actually supports |
| Animated outage replay timeline | Visually impressive; shows storm progression dynamically | High engineering cost for low analytical payoff; explicitly descoped in PROJECT.md v1.1 | Static calendar heatmap conveys temporal density without animation complexity |
| Automatic anomaly detection / spike alerts | "Flag unusual outage spikes automatically" | Requires baseline modeling, threshold tuning, and notification plumbing; false positives erode trust | Visible frequency chart surfaces spikes naturally; users notice them without algorithmic flagging |

## Feature Dependencies

```
Cause category filter (new)
    └──enhances──> Frequency chart
    └──enhances──> Duration histogram
    └──enhances──> Area rankings
    └──enhances──> ETR accuracy chart
    └──composes with──> Existing date range filter (both apply simultaneously via URL params)

Granular time presets (new)
    └──extends──> Existing date range filter (same URL param, new preset values)
    └──enhances──> Frequency chart (1hr/6hr presets useful during active storm)

Area rankings (new chart)
    └──requires──> Location field in SQLite (already stored by scraper v1.0)
    └──enables──> Cause breakdown by area (area grouping must exist first)

ETR accuracy chart
    └──requires──> ETR value at first-seen snapshot (data quality dependency — ETR may be null)
    └──requires──> Resolved timestamp (already tracked in v1.0 outage lifecycle)
    └──requires──> Business rule: which ETR value to use when ETR changed multiple times?

Duration histogram
    └──requires──> Duration field (already computed in v1.0 lifecycle tracking)
    └──independent──> ETR accuracy (no shared computation)

Calendar heatmap
    └──requires──> Cal-Heatmap JS library (new dependency — not Chart.js)
    └──independent──> Other charts (no shared data dependency; standalone aggregation query)

CSV/JSON export
    └──shares──> Same SQL query logic as timeline endpoint
    └──must respect──> All active filters (cause, date range) via URL params
```

### Dependency Notes

- **ETR accuracy requires upfront data quality validation.** If ETR was never set (null at first snapshot) or changed multiple times before resolution, accuracy calculation is ambiguous. Need a business rule: use ETR at first non-null snapshot? At last update before resolution? Document this decision in PITFALLS. Build a data quality check that counts how many resolved outages have a usable ETR value before shipping this chart — if fewer than 30% of outages have clean ETR data, the chart is misleading.
- **Cause breakdown by area requires data density guard.** With sparse data, a cross-tab of 10 causes × 20 areas produces many near-zero cells that suggest false precision. Limit to top-5 areas × top-5 causes, and display "insufficient data" state if fewer than N outages per area exist.
- **Cal-Heatmap is a new JS dependency (not Chart.js).** Adds ~50KB. Acceptable given existing Leaflet + Chart.js payload. Must be loaded separately. Not a plugin — standalone library with its own DOM target and data format.
- **All chart filters must compose.** Cause filter + date range should both apply simultaneously. This is consistent with the existing URL-param pattern from v1.0 — no architecture change needed, just ensure new filters add params rather than replacing them.
- **Granular presets (1hr, 6hr, 12hr, 1d, 3d) require no backend changes.** They translate to `start_date = now - N hours` at query time. The existing filter infrastructure handles this without modification.

## v1.1 Build Order

This is a subsequent milestone, not a greenfield MVP. Order by: (1) low cost + high value first, (2) dependencies before dependents.

### Phase 1 — Core Charts + Filter Extension (ship together)

- [ ] Cause category filter — foundational; all other charts benefit from it; low effort
- [ ] Granular time presets (1hr, 6hr, 12hr, 1d, 3d) — extends existing filter strip; no backend changes
- [ ] Outage frequency chart (daily/weekly bar) — highest user value, lowest cost; Chart.js already in stack
- [ ] Cause breakdown (sorted horizontal bar) — immediate analytical value; lowest complexity chart
- [ ] Area rankings (top-N horizontal bar) — answers the most common question; medium effort
- [ ] CSV/JSON export — low complexity; high credibility signal for analytical audience

### Phase 2 — Deeper Analytics (after Phase 1 stable)

- [ ] Duration histogram — meaningful only once users have explored frequency; no new dependencies
- [ ] Calendar heatmap — visually striking but requires new library (Cal-Heatmap); ship after simpler charts stable
- [ ] ETR accuracy chart — highest complexity due to data quality ambiguity; validate data coverage before building

### Future (v1.2+)

- [ ] Cause breakdown by area — requires sufficient data volume and careful UX for sparse-data cells

## Feature Prioritization Matrix

| Feature | User Value | Implementation Cost | Priority |
|---------|------------|---------------------|----------|
| Cause category filter | HIGH | LOW | P1 |
| Granular time presets | MEDIUM | LOW | P1 |
| Frequency chart (daily/weekly) | HIGH | LOW | P1 |
| Cause breakdown (horizontal bar) | HIGH | LOW | P1 |
| Area rankings | HIGH | MEDIUM | P1 |
| CSV export | MEDIUM | LOW | P1 |
| JSON export | LOW | LOW | P1 (parallel to CSV) |
| Duration histogram | MEDIUM | LOW | P2 |
| Calendar heatmap | MEDIUM | MEDIUM | P2 |
| ETR accuracy chart | HIGH (unique) | HIGH | P2 |
| Cause breakdown by area | MEDIUM | HIGH | P3 |

**Priority key:**
- P1: Ships in v1.1 Phase 1
- P2: Ships in v1.1 Phase 2 (same milestone, sequential)
- P3: v1.2+ consideration

## Chart Type Reference

| Visualization | Recommended Chart Type | Library | Rationale |
|---------------|----------------------|---------|-----------|
| Frequency over time | Vertical bar (per day or per week) | Chart.js | Bars communicate discrete event counts better than lines; easily grouped by cause |
| Cause breakdown | Horizontal sorted bar (top-N) | Chart.js | Industry standard for ranked categories with text labels; Pareto variant optional |
| Area rankings | Horizontal sorted bar (top-10-15) | Chart.js | Same rationale as cause breakdown; text labels are long, horizontal suits them |
| Duration histogram | Vertical bar (explicit duration buckets) | Chart.js | Standard histogram via bar type; bucket labels are more user-friendly than raw minutes |
| Calendar heatmap | Calendar grid (one cell per day) | Cal-Heatmap | Chart.js has no native support; Chart.HeatMap plugin discontinued; Cal-Heatmap is actively maintained with plugin architecture for sub-day resolution |
| ETR accuracy | Scatter plot or bar of error buckets | Chart.js | Scatter shows individual variance; bar of error buckets (early/on-time/late) is more scannable for non-technical users |
| Cause by area | Grouped or stacked horizontal bar (top-5 × top-5) | Chart.js | Stacked shows composition; grouped allows direct comparison; limit scope to avoid clutter |

## Competitor Feature Analysis

| Feature | Kubra Storm Center (live) | PowerOutage.us (commercial) | Our Approach |
|---------|--------------------------|------------------------------|--------------|
| Frequency chart | No — live state only | Yes (county-level, paid tiers) | Bar chart per day/week; filterable by cause |
| Area rankings | Cluster counts (live only) | Yes (county/state) | Sorted horizontal bar of historical outage counts by area |
| ETR accuracy | Not exposed publicly | No | Scatter/bar of ETR error distribution; novel to our historical snapshot model |
| Duration histogram | Not available | Not available | Bucketed bar chart; cause-filterable |
| Calendar heatmap | Not available | Not available | Cal-Heatmap; day-level cells; color = count or customers affected |
| Cause breakdown | Not available historically | No (US data lacks cause codes) | Horizontal sorted bar; integrates with cause filter |
| CSV/JSON export | Not available | Yes (paid) | Both formats from same filtered query; free |

## Sources

- [HEXstream Utility360 — ETR reporting patterns and importance of ETR accuracy](https://www.hexstream.com/capabilities/outage-management-analytics)
- [Chartwell — ETR accuracy expectations: customers want accurate ETR within 15 minutes](https://chartwellinc.com/blog/improving-etr-accuracy-leveraging-ai-and-addressing-key-challenges/)
- [INL Design Concepts for Outage Control Center dashboards — histograms for quantity, heatmaps for spatial concentration](https://inldigitallibrary.inl.gov/sites/sti/sti/6799608.pdf)
- [Smashing Magazine — UX strategies for real-time dashboards 2025 — color semantics, animation timing](https://www.smashingmagazine.com/2025/09/ux-strategies-real-time-dashboards/)
- [Cal-Heatmap official documentation](https://cal-heatmap.com/)
- [Cal-Heatmap GitHub — actively maintained, plugin architecture](https://github.com/wa0x6e/cal-heatmap)
- [Luzmo — chart type best practices: horizontal bar for ranked categories](https://www.luzmo.com/blog/chart-types)
- [Medium — ranking chart best practices: sorted horizontal bars for category rankings](https://medium.com/@antonioneto_17307/ranking-charts-425c900436f9)
- [Grafana heatmap documentation — temporal heatmap patterns](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/heatmap/)

---
*Feature research for: Hydro Ottawa outage analytics dashboard (v1.1 analytics milestone)*
*Researched: 2026-03-11*
