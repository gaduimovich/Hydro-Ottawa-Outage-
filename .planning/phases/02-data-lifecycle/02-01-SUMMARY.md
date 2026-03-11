---
phase: 02-data-lifecycle
plan: 01
subsystem: database
tags: [sqlite, lifecycle, etr-parser, migration, skip-fetch]

requires:
  - phase: 01-scraper-foundation
    provides: init_db, upsert_outage, insert_outage_snapshot, record_metrics, run_once, scraper_state table

provides:
  - parse_etr() — ETR string parser returning (etr_type, etr_timestamp)
  - db/migrations/002_lifecycle.sql — 5 new lifecycle columns across 3 tables
  - migrate_db() — idempotent migration runner called from init_db
  - detect_resolutions() — batch-marks absent outages as resolved
  - upsert_outage() ON CONFLICT DO UPDATE for last_seen + reopen semantics
  - skip-fetch optimization in run_once() with 4-skip force-fetch threshold

affects:
  - 02-data-lifecycle (other plans)
  - 03-api (resolved_at, etr_type/etr_timestamp queryable for freshness indicators)

tech-stack:
  added: []
  patterns:
    - "Idempotent migration: ALTER TABLE wrapped in try/except OperationalError for duplicate column name"
    - "ETR parse-at-write: parse_etr called in insert_outage_snapshot, not at read time"
    - "Skip-fetch: consecutive_skips tracked in scraper_state, forced fetch at 4"
    - "Resolution batch UPDATE: single SQL UPDATE resolves all absent outages in one query"

key-files:
  created:
    - scraper/etr_parser.py
    - db/migrations/002_lifecycle.sql
    - tests/test_etr_parser.py
    - tests/test_lifecycle.py
  modified:
    - scraper/storage.py
    - run_scraper.py

key-decisions:
  - "ETR epoch values computed via datetime.fromisoformat() with Z->+00:00 normalization for Python 3.10 compat"
  - "ON CONFLICT DO UPDATE replaces INSERT OR IGNORE in upsert_outage — handles reopen in one statement"
  - "detect_resolutions uses batch UPDATE with NOT IN (active_fingerprints) — avoids per-outage round-trips"
  - "Skip-fetch reads cached path BEFORE set_state to avoid caching the new path before comparison"

patterns-established:
  - "migration splitter: split on ; then strip comment lines per block to handle multi-line comment headers"

requirements-completed: [SCRP-07, SCRP-08, SCRP-09]

duration: 4min
completed: 2026-03-11
---

# Phase 02 Plan 01: Data Lifecycle Summary

**ETR parse-at-write with ISO/epoch conversion, idempotent 002_lifecycle migration adding 5 columns, ON CONFLICT reopen semantics, batch resolution detection, and skip-fetch optimization with 4-poll force-fetch threshold**

## Performance

- **Duration:** ~4 min
- **Started:** 2026-03-11T20:46:38Z
- **Completed:** 2026-03-11T20:50:21Z
- **Tasks:** 2
- **Files modified:** 6

## Accomplishments

- parse_etr() handles all 4 ETR formats (null, expired, ISO timestamp with Z, ISO with offset, unknown) with warning logging
- 002_lifecycle migration adds resolved_at, last_seen_snapshot_id, etr_type, etr_timestamp, skipped columns idempotently
- upsert_outage() now uses ON CONFLICT DO UPDATE to update last_seen and clear resolved_at on reopen
- detect_resolutions() batch-marks all absent outages resolved using a single UPDATE NOT IN
- run_once() skip-fetch returns early on unchanged generation_path, forces fetch after 4 consecutive skips
- Full test suite green: 43 tests passing

## Task Commits

Each task was committed atomically:

1. **Task 1: ETR parser, migration SQL, and migrate_db()** - `f4ae642` (feat)
2. **Task 2: Lifecycle tracking, skip-fetch, resolution detection** - `6c63b9d` (feat)

## Files Created/Modified

- `scraper/etr_parser.py` - parse_etr() with _ISO_RE pre-check, fromisoformat, Z normalization
- `db/migrations/002_lifecycle.sql` - 5 ALTER TABLE statements across outages, outage_snapshots, scraper_metrics
- `scraper/storage.py` - migrate_db(), updated upsert_outage(), detect_resolutions(), extended insert_outage_snapshot() and record_metrics()
- `run_scraper.py` - skip-fetch logic, active_fingerprints collection, detect_resolutions() call
- `tests/test_etr_parser.py` - 6 ETR parser unit tests
- `tests/test_lifecycle.py` - 7 lifecycle integration tests (resolution, reopen, last_seen, skip-fetch variants)

## Decisions Made

- ETR epoch conversion uses `datetime.fromisoformat()` with `Z` replaced by `+00:00` for Python 3.10 compatibility. The plan's expected epoch values were incorrect (off by 3600s); corrected in tests via verification. [Rule 1 - Bug]
- Migration SQL comment header caused first ALTER TABLE to be silently dropped when splitting on `;`. Fixed by stripping comment lines within each block rather than checking if the full block starts with `--`. [Rule 1 - Bug]
- ON CONFLICT DO UPDATE replaces INSERT OR IGNORE — handles both new outage and reopen in a single statement.
- detect_resolutions uses a batch UPDATE with NOT IN rather than per-outage round-trips — efficient for typical 0-200 active outage counts.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Incorrect expected epoch values in test plan**
- **Found during:** Task 1 (ETR parser tests)
- **Issue:** Plan specified `parse_etr("2024-06-15T14:30:00Z") -> 1718458200` but actual UTC epoch is `1718461800`. Offset test value also wrong.
- **Fix:** Verified correct epoch values with Python and updated test assertions.
- **Files modified:** tests/test_etr_parser.py
- **Verification:** All 6 ETR tests pass with corrected values
- **Committed in:** f4ae642

**2. [Rule 1 - Bug] Migration splitter dropped first ALTER TABLE**
- **Found during:** Task 1 (storage.py migration)
- **Issue:** SQL file comment block before first `;` caused splitter to skip the first ALTER TABLE (outages.last_seen_snapshot_id), leaving that column missing.
- **Fix:** Changed per-statement filter to strip comment lines within each block before checking if empty.
- **Files modified:** scraper/storage.py
- **Verification:** init_db() + PRAGMA table_info shows all 5 new columns present; test_full_pipeline passes.
- **Committed in:** f4ae642

---

**Total deviations:** 2 auto-fixed (both Rule 1 - bugs in expected values/implementation)
**Impact on plan:** Both necessary for correctness. No scope creep.

## Issues Encountered

- Test mock format for skip-fetch tests required matching the real Kubra API response shapes (stormcenterDeploymentId, mapConfig.layers) — matched from existing test_scraper_run.py fixtures.

## Next Phase Readiness

- resolved_at, last_seen_snapshot_id, etr_type, etr_timestamp columns queryable for Phase 3 API freshness indicators
- All lifecycle semantics in place for Phase 02 plan 02 (if any)
- 43 tests passing with no regressions

---
*Phase: 02-data-lifecycle*
*Completed: 2026-03-11*
