---
phase: quick
plan: 1
subsystem: ui
tags: [leaflet, leaflet-heat, heatmap, analytics, dashboard]

requires:
  - phase: 07-deeper-analytics
    provides: area_rankings API returning lat/lng grid coordinates with counts

provides:
  - Leaflet geographic heatmap replacing Cal-Heatmap calendar visualization
  - Outage density visualization centered on Ottawa

affects: []

tech-stack:
  added: [leaflet.heat@0.2.0 via CDN]
  patterns: [Leaflet map init-once with layer replace-on-refresh pattern]

key-files:
  created: []
  modified:
    - dashboard/templates/dashboard/index.html

key-decisions:
  - "leaflet.heat@0.2.0 via unpkg CDN — no build step, consistent with existing Leaflet pattern"
  - "Map initialized once (geoHeatmap singleton), heat layer replaced on each refresh — avoids re-creating map on filter change"
  - "area-rankings endpoint reused directly — no new API needed, lat/lng already in area string format"

patterns-established:
  - "Leaflet map singleton: initialize once in loadHeatmap(), replace only the heat layer on subsequent calls"

requirements-completed: [QUICK-1]

duration: 5min
completed: 2026-03-12
---

# Quick Task 1: Replace Calendar Heatmap with Leaflet Geographic Heatmap Summary

**Swapped Cal-Heatmap calendar visualization for a Leaflet geographic heatmap showing Ottawa outage density, reusing the existing area-rankings API**

## Performance

- **Duration:** ~5 min
- **Started:** 2026-03-12T04:51:19Z
- **Completed:** 2026-03-12T04:56:00Z
- **Tasks:** 1
- **Files modified:** 1

## Accomplishments
- Removed Cal-Heatmap CSS + JS CDN and D3 CDN (no longer needed)
- Added leaflet.heat@0.2.0 plugin after Leaflet JS script tag
- Replaced `#cal-heatmap` container with `#geo-heatmap` (400px height)
- Rewrote `loadHeatmap()` to fetch `/api/analytics/area-rankings`, parse `"lat,lng"` area strings into `[lat, lng, count]` triples, and render `L.heatLayer`
- Map centers on Ottawa (45.4215, -75.6972) at zoom 11 and refreshes on cause/date filter changes

## Task Commits

1. **Task 1: Replace Cal-Heatmap with Leaflet geographic heatmap** - `11c3f87` (feat)

## Files Created/Modified
- `dashboard/templates/dashboard/index.html` - Replaced Cal-Heatmap calendar section and all related JS/CSS with Leaflet geographic heatmap

## Decisions Made
- Reused existing `/api/analytics/area-rankings` endpoint — already returns lat/lng grid data with counts, no backend changes required
- Used leaflet.heat via unpkg CDN to stay consistent with project's no-build-step pattern

## Deviations from Plan
None - plan executed exactly as written.

## Issues Encountered
None.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Geographic heatmap is live and wired to all filter controls
- If area_rankings returns few/no data points, heatmap renders as empty map (graceful)

---
*Phase: quick-1*
*Completed: 2026-03-12*
