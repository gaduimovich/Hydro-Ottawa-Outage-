---
phase: 07-deeper-analytics
plan: 01
subsystem: api
tags: [sqlite, python, flask, analytics, histogram, heatmap]

# Dependency graph
requires:
  - phase: 05-core-charts
    provides: analytics_queries.py pattern, epoch_range_from_params, cause filter convention
  - phase: 06-data-export
    provides: streaming routes pattern, export architecture

provides:
  - duration_histogram() query function in analytics_queries.py
  - daily_outage_counts() query function in analytics_queries.py
  - /api/analytics/duration-histogram route
  - /api/analytics/daily-counts route
  - 11 new tests (7 unit + 4 integration)

affects: [07-02-frontend-charts]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "duration histogram: SQLite CASE bucketing with Python dict.get() for fixed ordering"
    - "daily counts: snapshots LEFT JOIN outages with cause in JOIN ON (not WHERE) for zero-count days"
    - "cause param ordering: when cause_clause in JOIN ON, cause param before from/to in tuple"

key-files:
  created:
    - tests/test_analytics_routes.py
  modified:
    - dashboard/analytics_queries.py
    - dashboard/routes.py
    - tests/test_analytics_queries.py

key-decisions:
  - "daily_outage_counts: cause filter in JOIN ON not WHERE — ensures zero-outage days still appear with count=0"
  - "duration_histogram: Python ordered list + dict.get() for fixed bucket order — SQLite GROUP BY alone unreliable"
  - "COUNT(o.fingerprint) used in daily_outage_counts — equivalent to COUNT(DISTINCT) since first_seen_snapshot_id is unique per outage"

patterns-established:
  - "New analytics query functions follow (db, from_epoch, to_epoch, cause_code=None) -> dict signature"
  - "New analytics routes follow existing epoch_range_from_params + request.args.get('cause') or None pattern"

requirements-completed: [ANLY-04, VIZN-01]

# Metrics
duration: 10min
completed: 2026-03-12
---

# Phase 7 Plan 01: Deeper Analytics Backend Summary

**SQLite duration histogram (4 fixed buckets) and daily outage count queries with Flask routes, 11 tests green, distinguishing scraper-gap days from zero-outage days via LEFT JOIN cause-in-ON pattern**

## Performance

- **Duration:** ~10 min
- **Started:** 2026-03-12T04:45:00Z
- **Completed:** 2026-03-12T04:55:00Z
- **Tasks:** 2
- **Files modified:** 4

## Accomplishments
- `duration_histogram()`: CASE-based bucketing into 0-1h/1-4h/4-12h/12h+ with NULL resolved_at excluded; always returns all 4 buckets in display order
- `daily_outage_counts()`: snapshots-first LEFT JOIN with cause filter in JOIN ON so zero-outage scraped days return count=0 rather than being absent
- Two new Flask routes (`/api/analytics/duration-histogram`, `/api/analytics/daily-counts`) following established analytics route pattern
- 11 new tests: 7 unit tests for query behavior + 4 integration tests for routes

## Task Commits

1. **Task 1: TDD query functions** - `6ca8560` (feat)
2. **Task 2: TDD API routes** - `7d51c59` (feat)

## Files Created/Modified
- `dashboard/analytics_queries.py` - Added duration_histogram() and daily_outage_counts()
- `dashboard/routes.py` - Added two new analytics routes + updated imports
- `tests/test_analytics_queries.py` - Appended 7 new behavioral tests
- `tests/test_analytics_routes.py` - Created with 4 route integration tests

## Decisions Made
- `daily_outage_counts` puts cause clause in JOIN ON not WHERE — critical for zero-outage days to appear (WHERE would convert LEFT JOIN to INNER JOIN)
- `duration_histogram` materializes all 4 buckets in Python using `dict.get(bucket, 0)` after SQL GROUP BY — SQLite GROUP BY ordering is unreliable for CASE aliases
- `COUNT(o.fingerprint)` sufficient in daily counts (no DISTINCT needed) — each outage row joins to exactly one snapshot via `first_seen_snapshot_id`

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Backend data layer complete for 07-02 frontend plan
- `/api/analytics/duration-histogram` returns `{"buckets": [{"label": str, "count": int}, ...]}` — 4 ordered buckets always present
- `/api/analytics/daily-counts` returns `{"days": [{"date": "YYYY-MM-DD", "count": int}, ...]}` — absent days = scraper downtime, count=0 = active day with no outages
- Full test suite green: 121 passing

---
*Phase: 07-deeper-analytics*
*Completed: 2026-03-12*
