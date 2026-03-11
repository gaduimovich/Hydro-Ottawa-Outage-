---
phase: 02-data-lifecycle
plan: "02"
subsystem: infra
tags: [apscheduler, scheduler, polling, retry, graceful-shutdown, threading]

requires:
  - phase: 02-01
    provides: run_once() function, BootstrapError exception, KubraClient

provides:
  - APScheduler-based continuous polling entrypoint (run_scheduler.py)
  - 15-minute interval polling with immediate first-run
  - BootstrapError resilience (swallowed, no retry)
  - Transient error retry-once pattern with 60s delay
  - Graceful SIGINT/SIGTERM shutdown via threading.Event
  - Scheduler lifecycle and retry tests

affects: [03-api]

tech-stack:
  added: [apscheduler>=3.10,<4 (3.11.2), tzlocal>=5.3.1]
  patterns:
    - Module-level KubraClient reused across scheduler polls
    - threading.Event for signal-driven shutdown
    - Separate single-shot vs continuous-poll entrypoints

key-files:
  created:
    - run_scheduler.py
    - tests/test_scheduler.py
  modified:
    - pyproject.toml
    - uv.lock

key-decisions:
  - "BootstrapError not retried in _poll_job — structural Kubra issue won't resolve in 60s"
  - "Module-level _client reused across polls — avoids recreating HTTP session per cycle"
  - "threading.Event used for shutdown coordination — avoids busy-wait on signal"
  - "Initial poll runs immediately in main() before scheduler interval fires"

patterns-established:
  - "Scheduler-level error swallowing: exceptions never propagate out of _poll_job to keep scheduler alive"
  - "Retry-once pattern: sleep(RETRY_DELAY_S) then attempt once more, swallow if fails"

requirements-completed: [SCRP-06]

duration: 10min
completed: 2026-03-11
---

# Phase 2 Plan 02: Scheduler Entrypoint Summary

**APScheduler 3.x continuous polling wrapper with retry-once resilience, BootstrapError swallowing, and SIGINT/SIGTERM graceful shutdown**

## Performance

- **Duration:** ~10 min
- **Started:** 2026-03-11T21:00:00Z
- **Completed:** 2026-03-11T21:10:00Z
- **Tasks:** 2
- **Files modified:** 4

## Accomplishments
- run_scheduler.py wraps run_once() with APScheduler BackgroundScheduler on configurable interval (default 15 min)
- BootstrapError swallowed at CRITICAL log level with no retry
- Non-bootstrap errors trigger exactly one retry after 60 seconds, then swallowed
- SIGINT and SIGTERM both set a threading.Event for graceful shutdown (waits for running job to finish)
- Initial poll fires immediately on startup — no 15-minute wait for first data
- 6 tests covering all error paths and scheduler lifecycle, 49 total suite green

## Task Commits

1. **Task 1: Create run_scheduler.py and install APScheduler** - `0b3964a` (feat)
2. **Task 2: Scheduler integration tests** - `6db71f3` (test)

## Files Created/Modified
- `run_scheduler.py` - Continuous polling entrypoint with APScheduler, retry logic, signal handling
- `tests/test_scheduler.py` - Scheduler unit tests and lifecycle test
- `pyproject.toml` - Added apscheduler>=3.10,<4 dependency
- `uv.lock` - Updated lockfile

## Decisions Made
- BootstrapError is not retried in the scheduler — it indicates a structural problem with the Kubra page that won't resolve within 60 seconds; retrying immediately would just generate more CRITICAL noise.
- Module-level `_client` is created once in main() and reused across polls — avoids tearing down and recreating the httpx Session every 15 minutes.
- `threading.Event.wait()` used for the main loop instead of a sleep loop — signal sets the event, main() unblocks immediately.
- `DB_PATH` is a module-level variable updated from args in main() so _poll_job() can access it without passing parameters (APScheduler jobs are called with no arguments by default).

## Deviations from Plan

None — plan executed exactly as written.

## Issues Encountered
None.

## User Setup Required
None — no external service configuration required.

## Next Phase Readiness
- Continuous polling infrastructure is complete; scraper can now run unattended
- Phase 3 (API) can start: run_scheduler.py and run_api.py will be separate processes sharing the SQLite WAL file
- No blockers

---
*Phase: 02-data-lifecycle*
*Completed: 2026-03-11*
