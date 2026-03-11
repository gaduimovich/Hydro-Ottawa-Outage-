# Phase 3: Dashboard - Context

**Gathered:** 2026-03-11
**Status:** Ready for planning

<domain>
## Phase Boundary

Web interface for browsing the historical outage record. Users can view a chronological timeline of past outages, filter by date range, see outage details, and check data freshness. No analytics charts, no area rankings, no data export — those belong in later phases.

</domain>

<decisions>
## Implementation Decisions

### Timeline Layout
- Vertical timeline with chronological outage nodes
- Rich preview per node: date/time, cause, customers affected, duration, crew status, ETR, location, planned/unplanned badge
- Color-coded nodes: different color for planned vs unplanned outages
- Paginated: 20-50 outages per page with prev/next navigation

### Filtering & Date Range
- Inline filter bar above the timeline with preset buttons (7d, 30d, 90d, 1y) and custom date picker
- Instant apply — clicking a preset or selecting dates immediately reloads the timeline
- Filter state persists in URL query params (e.g., /dashboard?range=7d or ?from=...&to=...)
- Default range: 7 days on first load

### Outage Detail View
- Side panel (slide-out on the right) when clicking a timeline entry — timeline stays visible
- Show just the latest ETR value, not ETR history across snapshots
- Mini map using Leaflet/OpenStreetMap showing the outage location pin
- Human-readable duration ("2h 15m", "Ongoing" if not resolved) — no raw timestamps

### Freshness Indicator
- Badge in the header bar: "Last scraped: X min ago" — visible on every page
- Stale threshold: 1 hour — badge color changes from green to yellow/red
- Auto-refresh: polls freshness endpoint every 60s to update badge without page reload

### Overall Page Layout
- Top navigation bar with app title ("Hydro Ottawa Tracker"), freshness badge, room for future pages
- Respects OS light/dark preference (system theme via CSS prefers-color-scheme)
- Styled with Tailwind CSS from CDN — no build step
- Flask + Jinja2 templates serving HTML with Chart.js from CDN for any future charts

### Empty & Error States
- No outages in range: message "No outages found" with quick links to try wider ranges (30d, 90d, All)
- Empty database (fresh install): same empty message — no special first-run experience
- Database connection error: dashboard chrome loads (header, nav) but timeline area shows inline error message

### Claude's Discretion
- Exact color palette for planned/unplanned and light/dark themes
- Page size within 20-50 range
- Leaflet map zoom level and tile provider
- Timeline node visual design (shape, spacing, connectors)
- Exact Tailwind classes and component structure
- How custom date picker is implemented (native input vs library)
- API endpoint structure (REST routes for timeline, detail, freshness)
- Responsive behavior on mobile (not discussed — use best judgment)

</decisions>

<specifics>
## Specific Ideas

- App title is "Hydro Ottawa Tracker" in the nav bar
- Vertical timeline feel — not a table or card grid
- Side panel for details keeps the user in context (timeline visible behind panel)
- Mini map gives instant geographic context for each outage
- Auto-refreshing freshness badge means the user always knows if data is current without manual refresh

</specifics>

<code_context>
## Existing Code Insights

### Reusable Assets
- `scraper/storage.py:init_db()` — Database initialization with WAL mode, schema, migrations
- `db/schema.sql` — Full schema: outages (with resolved_at, is_planned, lat/lng), outage_snapshots (with etr_type, etr_timestamp), snapshots, scraper_metrics
- `scraper/etr_parser.py` — ETR parsing already done at write time; etr_type and etr_timestamp columns ready for queries

### Established Patterns
- SQLite WAL mode for concurrent read (Flask) + write (scraper) access
- Raw Kubra values stored verbatim, normalization on read (SCRP-11)
- Fingerprint-based outage identity: SHA256(start_time, cause, lat_r, lng_r)[:16]
- scraper_metrics table records every poll with recorded_at timestamp — ready for freshness queries

### Integration Points
- Flask app reads same SQLite file as scraper (WAL enables concurrent access)
- `run_api.py` is the separate process for the web server (decided in PROJECT.md)
- scraper_metrics.recorded_at provides last-scrape timestamp for freshness badge
- outages.resolved_at + outages.first_seen_snapshot_id → snapshots.scraped_at gives duration calculation
- outage_snapshots has latest crew_status, etr, cust_affected per outage via MAX(snapshot_id)

</code_context>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 03-dashboard*
*Context gathered: 2026-03-11*
