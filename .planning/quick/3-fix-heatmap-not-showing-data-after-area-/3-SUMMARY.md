---
phase: quick-3
plan: "01"
subsystem: analytics
tags: [heatmap, leaflet, analytics, bug-fix]
dependency_graph:
  requires: []
  provides: ["/api/analytics/heatmap endpoint", "heatmap_data() query function"]
  affects: ["dashboard/analytics_queries.py", "dashboard/routes.py", "dashboard/templates/dashboard/index.html"]
tech_stack:
  added: []
  patterns: ["dedicated heatmap endpoint separate from area_rankings", "raw coordinate pipeline bypassing neighbourhood lookup"]
key_files:
  created: []
  modified:
    - dashboard/analytics_queries.py
    - dashboard/routes.py
    - dashboard/templates/dashboard/index.html
decisions:
  - "Separate heatmap data endpoint from area_rankings — area_rankings aggregates by neighbourhood name; heatmap needs raw coordinates"
  - "heatmap_data() reuses same SQL pattern (cause_clause, str.format, epoch range) as other analytics queries for consistency"
metrics:
  duration: "~5 minutes"
  completed_date: "2026-03-12"
  tasks_completed: 2
  files_modified: 3
---

# Quick Task 3: Fix Heatmap Not Showing Data After Area Rankings Change Summary

**One-liner:** Dedicated `/api/analytics/heatmap` endpoint returning raw `{lat, lng, count}` coordinate points, decoupled from the neighbourhood-name-returning `area_rankings` pipeline.

## What Was Done

The geographic heatmap broke when `area_rankings()` was changed (quick task 2) to return human-readable neighbourhood names (e.g., "Centretown") instead of "lat,lng" coordinate strings. The `loadHeatmap()` JS was still calling `/api/analytics/area-rankings` and trying to `split(',')` the area string — which now yielded `NaN` coordinates, filtering out all points.

**Fix:** Created a new dedicated heatmap data pipeline:

1. `heatmap_data()` in `analytics_queries.py` — queries raw rounded coordinates directly, grouped and counted, returning `{"points": [{lat, lng, count}, ...]}`
2. `/api/analytics/heatmap` route in `routes.py` — follows identical pattern to all other analytics routes
3. `loadHeatmap()` in `index.html` — updated to fetch from the new endpoint and parse `{lat, lng, count}` objects directly

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Add heatmap_data query and API route | 1b81bbe | analytics_queries.py, routes.py |
| 2 | Update loadHeatmap JS to use new endpoint | b5eb78b | index.html |

## Deviations from Plan

None — plan executed exactly as written.

## Self-Check

- [x] `heatmap_data` function exists in `dashboard/analytics_queries.py`
- [x] `/api/analytics/heatmap` route registered in `dashboard/routes.py`
- [x] `loadHeatmap()` fetches from `/api/analytics/heatmap`
- [x] `loadHeatmap()` parses `.points` array of `{lat, lng, count}` objects
- [x] Both commits exist (1b81bbe, b5eb78b)
- [x] Area rankings chart unaffected (still returns neighbourhood names via unchanged `area_rankings()`)

## Self-Check: PASSED
