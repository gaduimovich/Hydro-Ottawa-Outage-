---
phase: 01-scraper-foundation
plan: "01"
subsystem: database
tags: [sqlite, python, uv, pytest, storage, schema]

requires: []
provides:
  - "SQLite schema (5 tables: scraper_state, snapshots, outages, outage_snapshots, scraper_metrics)"
  - "scraper/storage.py: init_db, create_snapshot, upsert_outage, insert_outage_snapshot, record_metrics"
  - "scraper/state.py: get_state, set_state (scraper_state table persistence)"
  - "pyproject.toml with httpx, mercantile, python-dotenv deps and pytest test config"
  - "db/schema.sql: source of truth for all CREATE TABLE statements"
affects:
  - 01-scraper-foundation/01-02
  - 01-scraper-foundation/01-03
  - 02-polling-loop
  - 03-web-dashboard

tech-stack:
  added:
    - "httpx>=0.28 — HTTP client (scoped verify=False pattern)"
    - "mercantile>=1.2 — quadkey/tile math for Ottawa bounding box"
    - "python-dotenv>=1.0 — .env config loading"
    - "pytest>=8.0 — test runner"
    - "pytest-httpx>=0.35 — httpx request mocking for tests"
    - "uv — dependency management and virtual env"
  patterns:
    - "schema.sql as single source of truth, executed via conn.executescript() in init_db"
    - "WAL mode + synchronous=NORMAL + foreign_keys=ON set as PRAGMAs in init_db, not in schema file"
    - "INSERT OR IGNORE for upsert_outage (fingerprint-based idempotency)"
    - "INSERT OR REPLACE for set_state (key-value overwrite semantics)"
    - "All Kubra values stored verbatim; ETR stored as-is regardless of format"
    - "is_planned=1 when cause starts with SO_; lat/lng rounded to 4 decimal places for fingerprinting"

key-files:
  created:
    - "db/schema.sql — All CREATE TABLE statements and indexes"
    - "scraper/storage.py — DB init, snapshot creation, outage upsert, outage_snapshot insert, metrics"
    - "scraper/state.py — scraper_state key-value read/write"
    - "tests/test_storage.py — 15 tests covering SCRP-05 and SCRP-11"
    - "tests/conftest.py — db_conn and sample_marker_json fixtures"
    - "pyproject.toml — project config with all deps and pytest config"
    - ".env.example — DB_PATH, LOG_LEVEL, THROTTLE_MIN/MAX_MS"
    - ".gitignore — outages.db, .env, __pycache__, .venv"
  modified: []

key-decisions:
  - "PRAGMAs (WAL, synchronous, foreign_keys) set in Python init_db, not in schema.sql — schema.sql is DDL only"
  - "File-based SQLite required for WAL mode — :memory: does not support WAL (impacts test design)"
  - "uv project configured without hatchling build-system section — project is scripts-only, not a publishable package"

patterns-established:
  - "TDD: RED (failing tests committed) then GREEN (implementation) for each task"
  - "schema.sql relative path resolved via Path(__file__).parent.parent / 'db' / 'schema.sql'"
  - "conftest.py uses tmp_path fixture for file-based DB so WAL tests work correctly"

requirements-completed:
  - SCRP-05
  - SCRP-11

duration: 4min
completed: "2026-03-11"
---

# Phase 1 Plan 01: Project Scaffolding and Storage Layer Summary

**SQLite storage layer with 5-table schema, verbatim Kubra value persistence, scraper_state key-value store, and full pytest coverage for SCRP-05 and SCRP-11**

## Performance

- **Duration:** 4 min
- **Started:** 2026-03-11T20:07:26Z
- **Completed:** 2026-03-11T20:11:30Z
- **Tasks:** 2
- **Files modified:** 8

## Accomplishments

- 5-table SQLite schema (scraper_state, snapshots, outages, outage_snapshots, scraper_metrics) with indexes, created from db/schema.sql via executescript
- WAL mode enabled at DB init with foreign key enforcement; confirmed by test_wal_mode_enabled and test_foreign_keys_enabled
- All Kubra ETR variants (ISO timestamp, ETR-EXP, None, unknown string) stored verbatim without exception per SCRP-11
- scraper_state key-value persistence survives connection close/reopen per SCRP-05
- 15 passing tests covering all storage and state behaviors; full suite 27/27 green

## Task Commits

Each task was committed atomically:

1. **Task 1: Project scaffolding and SQLite schema** - `87dd0d2` (feat)
2. **Task 1 RED: Failing tests for schema** - n/a (schema verified inline)
3. **Task 2 RED: Failing tests for storage and state** - `82d0730` (test)
4. **Task 2 GREEN: Storage and state implementation** - `c71b520` (feat)

_Note: TDD tasks have separate RED (test) and GREEN (implementation) commits_

## Files Created/Modified

- `db/schema.sql` — All 5 CREATE TABLE statements and 3 indexes; PRAGMA-free (PRAGMAs in Python)
- `scraper/storage.py` — init_db, create_snapshot, upsert_outage, insert_outage_snapshot, record_metrics
- `scraper/state.py` — get_state/set_state backed by scraper_state table with INSERT OR REPLACE
- `tests/test_storage.py` — 15 tests: state persistence/restart/missing-key, snapshot creation, upsert idempotency, planned flag, lat/lng rounding, verbatim JSON, ETR variants, metrics, WAL mode, FK enforcement
- `tests/conftest.py` — db_conn (file-based via tmp_path) and sample_marker_json fixtures
- `pyproject.toml` — hydro-ottawa project with httpx, mercantile, python-dotenv and dev deps
- `.env.example` — DB_PATH, LOG_LEVEL, THROTTLE_MIN_MS, THROTTLE_MAX_MS
- `.gitignore` — outages.db, .env, __pycache__, .venv

## Decisions Made

- PRAGMAs excluded from schema.sql to keep DDL clean; set programmatically in init_db to avoid executescript PRAGMA-ordering issues
- hatchling build-system removed from pyproject.toml — project has no installable package root (scripts-only), hatchling auto-detection failed
- File-based SQLite used in tests (via pytest tmp_path) since WAL mode requires a real file; not :memory:

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Removed hatchling build-system from pyproject.toml**
- **Found during:** Task 1 (uv sync)
- **Issue:** hatchling could not detect the package root for a project named `hydro-ottawa` (hyphenated); uv sync failed to build editable install
- **Fix:** Removed `[build-system]` section entirely — project runs scripts directly via uv, no installable package needed
- **Files modified:** pyproject.toml
- **Verification:** `uv sync` exits 0; all tests import scraper modules correctly
- **Committed in:** 87dd0d2 (Task 1 commit)

---

**Total deviations:** 1 auto-fixed (1 blocking)
**Impact on plan:** Required fix — without it uv sync fails. No scope creep; project still functions exactly as designed.

## Issues Encountered

None beyond the hatchling build-system issue documented above.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Storage layer complete and tested; ready for Plan 02 (KubraClient HTTP module)
- Plan 02 tests (test_kubra_client.py) already committed as RED phase from prior orchestrator run
- db/schema.sql is the authoritative schema; any schema changes must go through this file

---
*Phase: 01-scraper-foundation*
*Completed: 2026-03-11*
