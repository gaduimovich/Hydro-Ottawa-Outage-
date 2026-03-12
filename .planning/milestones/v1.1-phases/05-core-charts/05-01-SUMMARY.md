---
phase: 05-core-charts
plan: 01
subsystem: database
tags: [sqlite, analytics, sql, aggregation, pytest, tdd]

requires:
  - phase: 04-analytics-foundation
    provides: stub analytics_queries.py with shape contracts, real cause_filter_options SQL, init_db fixture

provides:
  - Real SQL aggregation for outage_frequency, cause_breakdown, area_rankings
  - Epoch range filtering via snapshots.scraped_at JOIN (not start_time TEXT)
  - NULL cause mapped to "Unknown" string in cause_breakdown
  - NULL lat/lng exclusion in area_rankings
  - cause_code filter support on all three aggregate functions
  - Behavioral test suite with seed_outage() fixture helper

affects: [05-api-routes, 05-charts-ui]

tech-stack:
  added: []
  patterns:
    - "cause_clause pattern: conditional AND clause via str.format() with cause_clause placeholder"
    - "params tuple built conditionally: (from, to, cause_code) if cause_code else (from, to)"
    - "Always JOIN snapshots s ON s.id = o.first_seen_snapshot_id for epoch range queries"
    - "LIMIT 500 on all aggregation queries"

key-files:
  created: []
  modified:
    - dashboard/analytics_queries.py
    - tests/test_analytics_queries.py

key-decisions:
  - "Use snapshots.scraped_at BETWEEN for epoch range (not outages.start_time which is TEXT)"
  - "COALESCE(o.cause, 'Unknown') in SELECT, but GROUP BY o.cause — handles NULL grouping correctly"
  - "str.format() with cause_clause placeholder for conditional SQL (not f-strings, not ORM)"

patterns-established:
  - "cause_clause pattern: build conditional WHERE clause fragment, append to params tuple"

requirements-completed:
  - ANLY-01
  - ANLY-02
  - ANLY-06

duration: 2min
completed: 2026-03-12
---

# Phase 05 Plan 01: Analytics Queries - Real SQL Summary

**SQLite GROUP BY aggregation replacing hardcoded stubs in outage_frequency, cause_breakdown, and area_rankings, with 7 behavioral tests covering range boundaries, NULL handling, cause filtering, and coord exclusion.**

## Performance

- **Duration:** ~2 min
- **Started:** 2026-03-12T00:46:10Z
- **Completed:** 2026-03-12T00:47:24Z
- **Tasks:** 2 (TDD: 1 test commit + 1 implementation commit)
- **Files modified:** 2

## Accomplishments

- Replaced all three stub functions with real SQL using JOIN to snapshots table for epoch range filtering
- NULL cause codes map to "Unknown" via COALESCE in cause_breakdown
- NULL lat/lng coordinates excluded from area_rankings via `AND o.lat_rounded IS NOT NULL`
- All three functions accept optional cause_code filter with conditional SQL clause
- 7 behavioral tests added covering every requirement; seed_outage() fixture reduces boilerplate
- Full suite: 89 tests passing, 0 failures

## Task Commits

1. **Task 1: Add behavioral tests (RED)** - `42ee467` (test)
2. **Task 2: Replace stubs with real SQL (GREEN)** - `d838b29` (feat)

## Files Created/Modified

- `dashboard/analytics_queries.py` - Three stub functions replaced with real SQL aggregation queries
- `tests/test_analytics_queries.py` - 7 behavioral tests added with seed_outage() fixture helper

## Decisions Made

- Used `str.format()` with `cause_clause` placeholder for conditional SQL — consistent with RESEARCH.md pattern
- GROUP BY uses `o.cause` (raw column) while SELECT uses `COALESCE(o.cause, 'Unknown')` — correct grouping behavior with NULL

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- All three aggregate functions return real DB results; API routes can be built on top
- cause_filter_options() was already real SQL — untouched
- Epoch range filter pattern is established and tested

---
*Phase: 05-core-charts*
*Completed: 2026-03-12*
