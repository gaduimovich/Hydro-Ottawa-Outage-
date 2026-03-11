---
phase: 01-scraper-foundation
plan: "03"
subsystem: scraper
tags: [python, sqlite, httpx, pytest, pytest-httpx, tdd, kubra, run_scraper]

requires:
  - phase: 01-scraper-foundation/01-01
    provides: "scraper/storage.py, scraper/state.py, db/schema.sql — DB layer"
  - phase: 01-scraper-foundation/01-02
    provides: "scraper/kubra_client.py — KubraClient, BootstrapError, fetch_with_retry"
provides:
  - "run_scraper.py — single-run scraper entrypoint with full Kubra discovery chain"
  - "make_fingerprint() — SHA256-based 16-char fingerprint (start_time|cause|lat_r|lng_r)"
  - "run_once(db_path, client, conn) — testable pipeline function used by integration tests"
  - "tests/test_scraper_run.py — 2 integration tests covering full pipeline and failure metrics"
affects:
  - 02-polling-loop
  - 03-web-dashboard

tech-stack:
  added: []
  patterns:
    - "run_once() extracted from main() for testability — tested without spawning a subprocess"
    - "KubraClient(throttle_min_ms=0, throttle_max_ms=0) in tests to skip inter-tile delays"
    - "metrics recorded on both success (error_count=0) and failure (error_count=1) paths"
    - "BootstrapError re-raised after recording metrics so callers can sys.exit(1)"
    - "conn parameter accepted by run_once() so tests can inspect DB after the call"

key-files:
  created:
    - "run_scraper.py — entrypoint with argparse (--db-path, --verbose), dotenv, main() + run_once()"
    - "tests/test_scraper_run.py — 2 integration tests using pytest-httpx mocks"
  modified: []

key-decisions:
  - "run_once() accepts optional conn parameter — enables tests to inspect DB after the call without reopening"
  - "make_fingerprint() implemented in run_scraper.py (not imported from storage) — storage module is DB-only"
  - "Tile throttling disabled in tests via KubraClient(throttle_min_ms=0, throttle_max_ms=0)"

patterns-established:
  - "TDD RED commit (test(01-03)) then GREEN commit (feat(01-03)) for each task"
  - "Integration tests import run_once() not main() — avoids argparse/sys.exit in test scope"

requirements-completed: [SCRP-01, SCRP-02, SCRP-03, SCRP-04, SCRP-05, SCRP-10, SCRP-11]

duration: 2min
completed: "2026-03-11"
---

# Phase 1 Plan 03: Scraper Entrypoint Summary

**run_scraper.py with run_once() pipeline function, make_fingerprint() fingerprint helper, and 2 pytest-httpx integration tests covering full chain and failure metric recording**

## Performance

- **Duration:** ~2 min
- **Started:** 2026-03-11T20:13:35Z
- **Completed:** 2026-03-11T20:15:19Z
- **Tasks:** 1 (TDD: RED + GREEN; Task 2 = checkpoint:human-verify)
- **Files modified:** 2

## Accomplishments

- run_scraper.py executes full Kubra discovery chain: bootstrap -> currentState -> configuration -> tiles -> SQLite
- Stable values (instance_id, view_id, deployment_id, last_generation_path, report_uuid_N) cached in scraper_state after each successful run
- scraper_metrics row recorded on every run attempt — success (error_count=0) or failure (error_count=1)
- Integration tests mock all HTTP endpoints with pytest-httpx; zero real network calls in tests
- 29/29 tests pass (full suite: 12 kubra_client + 2 scraper_run + 15 storage)

## Task Commits

Each task was committed atomically:

1. **Task 1 RED: failing integration tests** - `b93fb46` (test)
2. **Task 1 GREEN: run_scraper.py implementation** - `1acf4ac` (feat)

_Note: TDD tasks have separate RED (test) and GREEN (implementation) commits_

## Files Created/Modified

- `run_scraper.py` — Single-run entrypoint: argparse (--db-path, --verbose), dotenv loading, KubraClient setup, run_once() pipeline, main()
- `tests/test_scraper_run.py` — Integration tests: test_full_pipeline (mocks all endpoints, verifies snapshot/outage/outage_snapshot/scraper_state/scraper_metrics) and test_bootstrap_failure_records_metric

## Decisions Made

- `run_once()` accepts optional `conn` parameter so tests can inspect DB state after the call without reopening the file
- `make_fingerprint()` implemented in `run_scraper.py` (not in `scraper/storage.py`) — storage module is DB-only per project architecture
- Tile throttling disabled in integration tests (`KubraClient(throttle_min_ms=0, throttle_max_ms=0)`) to keep test suite fast

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None — no external service configuration required.

## Next Phase Readiness

- Phase 1 complete: run_scraper.py executes full scrape cycle and stores to SQLite
- Task 2 (checkpoint:human-verify) requires human to optionally run against live Kubra endpoints
- Phase 2 (polling loop with APScheduler) can import run_once() from run_scraper directly
- No blockers for Phase 2

---
*Phase: 01-scraper-foundation*
*Completed: 2026-03-11*
