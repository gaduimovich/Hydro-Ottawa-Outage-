# Phase 1: Scraper Foundation - Context

**Gathered:** 2026-03-11
**Status:** Ready for planning

<domain>
## Phase Boundary

Working Kubra HTTP client that discovers outage data endpoints, fetches individual outage markers from cluster tiles, and stores raw data in SQLite. No scheduling, no lifecycle tracking, no dashboard — just a single successful scrape run.

</domain>

<decisions>
## Implementation Decisions

### Tile Coverage Strategy
- Claude's discretion on approach (bounding box scan vs derive from reports vs hardcoded tiles)
- Prefer fewer HTTP requests over more precise location data — use lower zoom level tiles
- 404 on empty tiles is expected — log a summary at end of cycle ("0 active outages across N tiles checked"), not per-tile
- Gentle throttle between tile requests (e.g., 100-500ms delay) to avoid being blocked

### Error & Retry Behavior
- If currentState or config API fails: retry 2-3 times with backoff before giving up for this cycle
- Partial tile failures: save successfully fetched markers, log which tiles failed, continue
- Unexpected API response shape: store raw JSON regardless, log warnings for unknown fields/formats
- Bootstrap failure (can't scrape instanceId/viewId from HTML): HALT scraper entirely — stale IDs risk fetching wrong data. Do not fall back to cached values for bootstrap.

### Data Storage Shape
- Snapshot pattern: outages table + snapshots table + junction table (outage_snapshots)
- Each poll creates a snapshot record; markers link to snapshots where they appeared
- This produces time-series data for Phase 3 dashboard (outage evolution, customer count changes, ETR updates over time)
- Store BOTH raw JSON blob AND parsed columns per marker — future-proof if Kubra adds fields
- Lat/lng rounded to 4 decimal places (~11m precision) for fingerprinting
- Fingerprint: composite of (start_time, cause, lat_rounded, lng_rounded)
- SQLite WAL mode enabled at DB init
- Raw Kubra values stored verbatim, normalization happens on read

### Logging & Observability
- Stdout only — no log files (redirect externally if needed)
- Claude's discretion on default verbosity, with --verbose flag for debugging
- Track operational metrics in SQLite (scraper_metrics table): poll count, error count, avg duration, markers fetched — feeds Phase 3 freshness indicator

### Claude's Discretion
- Tile coverage approach (bounding box vs report-derived vs other)
- Exact zoom level for tiles
- Default log verbosity level
- Throttle delay amount between tile requests
- Retry backoff strategy (exponential, linear, etc.)

</decisions>

<specifics>
## Specific Ideas

- User explicitly wants time-series data from snapshots — each poll's state must be preserved, not just latest
- User is concerned about being blocked by the outage API — throttling and conservative request patterns are important
- Bootstrap values (instanceId/viewId) are safety-critical — if they can't be verified fresh, halt rather than risk stale data

</specifics>

<code_context>
## Existing Code Insights

### Reusable Assets
- None — greenfield project

### Established Patterns
- None — first phase establishes patterns

### Integration Points
- SQLite database will be shared with Phase 2 (scheduler) and Phase 3 (Flask dashboard) via WAL mode
- scraper_metrics table feeds Phase 3 data freshness indicator
- Snapshot pattern enables Phase 2 lifecycle tracking and Phase 3 time-series views

</code_context>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 01-scraper-foundation*
*Context gathered: 2026-03-11*
