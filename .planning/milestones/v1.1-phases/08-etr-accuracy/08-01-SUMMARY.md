---
phase: 08-etr-accuracy
plan: 01
subsystem: analytics-backend
tags: [etr, analytics, sqlite, tdd, api]
dependency_graph:
  requires: []
  provides: [etr_accuracy_query, etr_accuracy_route]
  affects: [dashboard/analytics_queries.py, dashboard/routes.py]
tech_stack:
  added: []
  patterns: [correlated-subquery-max-snapshot-id, str.format-cause-clause, epoch_range_from_params]
key_files:
  created: []
  modified:
    - dashboard/analytics_queries.py
    - dashboard/routes.py
    - tests/test_analytics_queries.py
    - tests/test_analytics_routes.py
decisions:
  - "etr_accuracy() uses two separate COUNT queries for denominator (any etr_type) and numerator (etr_type='timestamp') — keeps coverage math clean"
  - "Points query uses MAX(snapshot_id) correlated subquery consistent with existing export query pattern"
  - "resolved_at column included directly in points SELECT — no second query needed"
metrics:
  duration: ~10 minutes
  completed: 2026-03-12
  tasks_completed: 2
  files_modified: 4
---

# Phase 8 Plan 01: ETR Accuracy Backend Summary

**One-liner:** JWT-free SQLite analytics query + Flask route returning ETR scatter data with coverage rate using last-timestamp-before-resolution selection rule.

## What Was Built

Added the `etr_accuracy()` query function to `dashboard/analytics_queries.py` and the `/api/analytics/etr-accuracy` route to `dashboard/routes.py`, with full TDD test coverage.

### etr_accuracy() Function

- Constant `ETR_ACCURACY_THRESHOLD = 0.30` for 30% coverage threshold
- **Denominator query (M):** COUNT(DISTINCT fingerprint) of resolved outages with any non-null `etr_type` snapshot
- **Numerator query (N):** COUNT(DISTINCT fingerprint) of resolved outages with `etr_type = 'timestamp'` snapshot
- **Points query:** Correlated subquery selects `MAX(snapshot_id)` where `etr_type='timestamp'` AND `scraped_at <= resolved_at` — last valid ETR before resolution
- Computes `predicted_hours`, `actual_hours`, `error_hours` in Python from epoch integers
- Returns `{"coverage": {"n", "m", "pct"}, "points": [...]}`

### /api/analytics/etr-accuracy Route

Follows exact `api_analytics_duration_histogram` pattern: `epoch_range_from_params`, optional cause filter via `request.args.get("cause") or None`, `get_db()`, `jsonify(etr_accuracy(...))`.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Write failing tests (RED) | 6df70c6 | tests/test_analytics_queries.py, tests/test_analytics_routes.py |
| 2 | Implement query + route (GREEN) | 3a0cf32 | dashboard/analytics_queries.py, dashboard/routes.py, tests/test_analytics_queries.py |

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] outage_snapshots.raw_json NOT NULL constraint**
- **Found during:** Task 2 (first test run)
- **Issue:** `outage_snapshots` table has `raw_json TEXT NOT NULL` — test fixture seed helper omitted it
- **Fix:** Added `raw_json='{}'` placeholder to both INSERT statements in `seed_etr_outage` helper
- **Files modified:** tests/test_analytics_queries.py
- **Commit:** 3a0cf32 (included in implementation commit)

**2. [Rule 1 - Bug] First points_sql draft missing resolved_at column**
- **Found during:** Task 2 (code review before running tests)
- **Issue:** Initial draft SELECT omitted `o.resolved_at`, which is needed to compute `actual_hours`
- **Fix:** Added `o.resolved_at` to SELECT list before executing query — removed abandoned intermediate code
- **Files modified:** dashboard/analytics_queries.py
- **Commit:** 3a0cf32

## Verification

Full test suite: 131 passed, 0 failed.

```
uv run pytest -x -q
131 passed, 2 warnings in 2.66s
```

## Self-Check: PASSED

- `/Users/gduimovi/dev/hydroOttawa/dashboard/analytics_queries.py` — contains `def etr_accuracy`
- `/Users/gduimovi/dev/hydroOttawa/dashboard/routes.py` — contains `etr-accuracy`
- `/Users/gduimovi/dev/hydroOttawa/tests/test_analytics_queries.py` — contains `test_etr_accuracy`
- Commits 6df70c6 and 3a0cf32 exist on main branch
