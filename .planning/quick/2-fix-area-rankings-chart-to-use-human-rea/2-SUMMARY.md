---
phase: quick-2
plan: 1
subsystem: analytics
tags: [area-rankings, neighbourhoods, chart-labels, ux]
dependency_graph:
  requires: []
  provides: [neighbourhood-lookup, area-rankings-human-labels]
  affects: [dashboard/analytics_queries.py]
tech_stack:
  added: []
  patterns: [static-dict-lookup, 1-decimal-grid-aggregation]
key_files:
  created:
    - dashboard/neighbourhoods.py
  modified:
    - dashboard/analytics_queries.py
    - tests/test_analytics_queries.py
decisions:
  - Static dict mapping chosen over geocoding API — zero dependencies, zero latency, offline-safe
  - 1-decimal rounding (~11km grid) chosen to aggregate Ottawa outage data into meaningful neighbourhood blocks
  - Python-side aggregation after SQL query handles the case where multiple grid cells map to the same neighbourhood name
metrics:
  duration: ~10 minutes
  completed: "2026-03-12"
  tasks_completed: 2
  files_changed: 3
---

# Quick Task 2: Fix Area Rankings Chart to Use Human-Readable Neighbourhood Names

**One-liner:** Static dict mapping 19 Ottawa neighbourhoods from 1-decimal lat/lng grid cells, with Python aggregation replacing raw coordinate pair chart labels.

## What Was Done

### Task 1: Neighbourhood mapping module and area_rankings update

Created `dashboard/neighbourhoods.py` with `NEIGHBOURHOOD_MAP` (19 entries covering major Ottawa areas) and a `lookup(lat, lng) -> str` helper that rounds to 1 decimal and falls back to `"lat, lng"` format for unknown areas.

Updated `area_rankings()` in `dashboard/analytics_queries.py` to:
- GROUP BY `ROUND(lat_rounded, 1), ROUND(lng_rounded, 1)` instead of raw columns
- SELECT rounded lat/lng as separate numeric values
- Resolve each grid cell to a neighbourhood name via `neighbourhoods.lookup()`
- Aggregate counts in Python for cells that resolve to the same neighbourhood name
- Sort final result by count descending

### Task 2: Tests for neighbourhood lookup and aggregation

Added 3 new tests to `tests/test_analytics_queries.py`:
- `test_neighbourhood_lookup_known_coord`: verifies `lookup(45.42, -75.69)` returns `"Centretown/Downtown"`
- `test_neighbourhood_lookup_fallback`: verifies `lookup(46.0, -74.0)` returns `"46.0, -74.0"`
- `test_area_rankings_aggregates_by_neighbourhood`: inserts 3 outages all rounding to (45.4, -75.7), confirms they aggregate into 1 entry with count=3 and area="Centretown/Downtown"

Also fixed `test_area_rankings_cause_filter` which previously asserted `"45.39" in area` (raw coordinate format) — updated to check that area is a non-empty string.

## Deviations from Plan

None — plan executed exactly as written.

## Self-Check

- [x] `dashboard/neighbourhoods.py` exists with NEIGHBOURHOOD_MAP (19 entries)
- [x] `dashboard/analytics_queries.py` imports and uses neighbourhoods module
- [x] All 26 tests pass (`uv run python -m pytest tests/test_analytics_queries.py`)
- [x] Task 1 commit: ec8e795
- [x] Task 2 commit: e0e9a47
