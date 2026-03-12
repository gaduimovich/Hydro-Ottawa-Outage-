---
phase: 04-analytics-foundation
plan: 01
subsystem: database, ui
tags: [sqlite, flask, tailwind, filters, indexes]

requires:
  - phase: 03-lifecycle-tracking
    provides: outages schema with resolved_at and lifecycle columns, scraper/storage.py migration pattern

provides:
  - _PRESET_HOURS dict (1h, 6h, 12h, 1d, 3d) in dashboard/queries.py
  - epoch_range_from_params() extended to handle sub-day presets
  - Sub-day filter pill buttons in dashboard HTML (1h, 6h, 12h, 1d)
  - db/migrations/003_analytics_indexes.sql with idx_outages_cause, idx_outages_resolved_at, idx_outage_snapshots_etr_timestamp
  - migrate_db() applies migration 003 on every init_db() call

affects:
  - Phase 5 analytics queries (indexes speed up cause/resolved_at GROUP BY queries)
  - Phase 5 cause filter dropdown (idx_outages_cause ready)

tech-stack:
  added: []
  patterns:
    - "Sub-day filter presets stored in _PRESET_HOURS dict, checked before ValueError raise"
    - "Migration 003 uses CREATE INDEX IF NOT EXISTS — fully idempotent, no error handling needed"
    - "New preset buttons use identical preset-btn CSS class, auto-participate in highlightActivePreset()"

key-files:
  created:
    - db/migrations/003_analytics_indexes.sql
    - tests/test_analytics_indexes.py
  modified:
    - dashboard/queries.py
    - dashboard/templates/dashboard/index.html
    - scraper/storage.py
    - tests/test_dashboard.py

key-decisions:
  - "Created tests/test_analytics_indexes.py instead of writing to existing test_analytics_queries.py — that file is a pre-existing Phase 5 stub that imports dashboard.analytics_queries (not yet built)"
  - "3d preset included in _PRESET_HOURS even though UI only exposes 1h/6h/12h/1d — kept for API-level flexibility matching plan spec"

patterns-established:
  - "Preset check order: _PRESET_DAYS first, _PRESET_HOURS second, ValueError last — preserves backward compat"

requirements-completed:
  - FILT-01

duration: 12min
completed: 2026-03-12
---

# Phase 4 Plan 01: Sub-day Timeline Filters and Analytics Indexes Summary

**Sub-day filter presets (1h, 6h, 12h, 1d) added to dashboard timeline with three SQLite analytics indexes for Phase 5 aggregation**

## Performance

- **Duration:** 12 min
- **Started:** 2026-03-12T00:04:11Z
- **Completed:** 2026-03-12T00:06:11Z
- **Tasks:** 2
- **Files modified:** 6

## Accomplishments
- Extended `epoch_range_from_params()` with `_PRESET_HOURS` dict and backward-compatible preset resolution
- Added 1h, 6h, 12h, 1d pill buttons to dashboard filter bar with visual separator between sub-day and day+ groups
- Created migration 003 with three `CREATE INDEX IF NOT EXISTS` statements; `migrate_db()` applies it on every `init_db()` call
- 73 tests passing (up from 17 in test_dashboard.py + 2 new index verification tests)

## Task Commits

Each task was committed atomically:

1. **Task 1: Add sub-day filter presets and analytics indexes** - `2d4dfed` (feat)
2. **Task 2: Add sub-day preset tests and index verification tests** - `e327ac0` (test)

## Files Created/Modified
- `dashboard/queries.py` - Added `_PRESET_HOURS`, updated `epoch_range_from_params()` to check hours before raising ValueError
- `dashboard/templates/dashboard/index.html` - Added 1h/6h/12h/1d preset buttons, visual separator between groups
- `db/migrations/003_analytics_indexes.sql` - Three `CREATE INDEX IF NOT EXISTS` statements for cause, resolved_at, etr_timestamp
- `scraper/storage.py` - Extended `migrate_db()` to apply migration 003 after migration 002
- `tests/test_dashboard.py` - Added `test_timeline_filter_preset_subday` parametrized over 1h/6h/12h/1d
- `tests/test_analytics_indexes.py` - New file: `test_indexes_exist` and `test_cause_index_used_in_query_plan`

## Decisions Made
- Wrote index tests to `tests/test_analytics_indexes.py` rather than the existing `tests/test_analytics_queries.py`, which is a pre-existing Phase 5 stub that fails to import `dashboard.analytics_queries` (not yet built). Adding to that file would conflate two concerns.
- Included `3d` in `_PRESET_HOURS` as spec'd in the plan even though the UI only exposes 4 buttons (1h/6h/12h/1d) — keeps the API layer flexible.

## Deviations from Plan

**1. [Rule 3 - Blocking] Used new file test_analytics_indexes.py instead of test_analytics_queries.py**
- **Found during:** Task 2 (test authoring)
- **Issue:** `tests/test_analytics_queries.py` already exists as a Phase 5 stub importing `dashboard.analytics_queries` (ModuleNotFoundError). Writing index tests there would remain broken.
- **Fix:** Created `tests/test_analytics_indexes.py` with the same test content specified in the plan.
- **Files modified:** tests/test_analytics_indexes.py (created)
- **Verification:** Both new tests pass; pre-existing file untouched
- **Committed in:** e327ac0

---

**Total deviations:** 1 auto-routed (Rule 3 - blocking import conflict)
**Impact on plan:** No scope change; all specified tests authored and passing under the new filename.

## Issues Encountered
None beyond the pre-existing test_analytics_queries.py stub conflict handled above.

## Next Phase Readiness
- FILT-01 complete: sub-day filter presets working end-to-end
- Three analytics indexes in place — Phase 5 cause breakdown and area ranking queries can use them immediately
- `idx_outages_cause` ready for Phase 5 cause filter dropdown

---
*Phase: 04-analytics-foundation*
*Completed: 2026-03-12*
