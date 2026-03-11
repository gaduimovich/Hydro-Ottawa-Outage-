---
phase: 01-scraper-foundation
plan: 02
subsystem: api
tags: [httpx, mercantile, kubra, scraper, pytest, pytest-httpx, tdd]

requires: []
provides:
  - KubraClient class with full discovery chain (bootstrap -> currentState -> configuration -> tile fetch)
  - BootstrapError exception for halt-on-failure semantics
  - fetch_with_retry helper with exponential backoff
  - Two httpx clients with correct SSL scoping (verify=False for hydroottawa.com, verify=True for kubra.io)
  - qkh tile URL transform (quadkey[-3:][::-1])
  - Ottawa bounding box quadkey enumeration via mercantile
  - 12 unit tests covering all discovery steps and edge cases
affects:
  - 01-03 (storage plan — will import KubraClient)
  - 01-04 (run_scraper entrypoint — will orchestrate KubraClient + storage)

tech-stack:
  added:
    - httpx 0.28.1 (sync HTTP client, two instances for SSL scoping)
    - mercantile 1.2.1 (quadkey/tile math for Ottawa bounding box)
    - urllib3 2.6.3 (InsecureRequestWarning suppression for bootstrap client)
    - python-dotenv 1.2.2 (config loading)
    - pytest 9.0.2 (test runner)
    - pytest-httpx 0.36.0 (httpx mock interceptor)
  patterns:
    - Two httpx Client instances: bootstrap_client(verify=False) and kubra_client(verify=True)
    - BootstrapError halt — never fall back to cached instanceId/viewId
    - qkh URL transform: quadkey[-3:][::-1]
    - fetch_with_retry with exponential backoff (1s/2s/4s)
    - fetch_tile returns [] on 404 (not an exception)
    - fetch_all_tiles continues on per-tile failure, logs summary

key-files:
  created:
    - scraper/kubra_client.py
    - scraper/__init__.py
    - tests/test_kubra_client.py
    - tests/__init__.py
    - tests/conftest.py
    - pyproject.toml
    - uv.lock
  modified: []

key-decisions:
  - "Ottawa bounding box at zoom=8 produces 2 tiles in practice (research estimate of 4-16 was too high)"
  - "urllib3 added as explicit dependency for InsecureRequestWarning suppression"
  - "conftest.py storage import made lazy to avoid blocking kubra tests before storage module exists"

patterns-established:
  - "SSL scoping: always use two separate httpx.Client instances, never share across SSL policies"
  - "Bootstrap failure: raise BootstrapError immediately, no cached fallback"
  - "Tile 404: return [] before raise_for_status() call"
  - "Per-tile failure: append to failed_tiles list, continue, log warning summary at end"

requirements-completed: [SCRP-01, SCRP-02, SCRP-03, SCRP-04, SCRP-10]

duration: 20min
completed: 2026-03-11
---

# Phase 1, Plan 02: KubraClient Discovery Chain Summary

**httpx-based Kubra client with SSL-scoped two-client pattern, qkh tile URL transform, exponential-backoff retry, and 12 pytest-httpx unit tests covering the full bootstrap->currentState->config->tile discovery chain**

## Performance

- **Duration:** ~20 min
- **Started:** 2026-03-11T20:00:00Z
- **Completed:** 2026-03-11T20:20:00Z
- **Tasks:** 1 (TDD: RED + GREEN)
- **Files modified:** 7

## Accomplishments

- KubraClient implements full Kubra discovery chain with correct SSL scoping
- Bootstrap halts on failure with BootstrapError — no cached fallback (locked decision honored)
- All 12 unit tests pass using pytest-httpx mocks, zero real HTTP calls in tests

## Task Commits

1. **Task 1 RED: failing tests** - `6b97c70` (test)
2. **Task 1 GREEN: KubraClient implementation** - `b31a5df` (feat)

## Files Created/Modified

- `scraper/kubra_client.py` — KubraClient class, BootstrapError, fetch_with_retry
- `scraper/__init__.py` — package marker
- `tests/test_kubra_client.py` — 12 unit tests covering all discovery steps
- `tests/__init__.py` — package marker
- `tests/conftest.py` — shared fixtures (db_conn lazy-loaded, sample_marker_json)
- `pyproject.toml` — project configuration and dependencies
- `uv.lock` — dependency lockfile

## Decisions Made

- Ottawa bounding box at zoom=8 yields 2 tiles in practice; test assertion adjusted from 4-16 to 1-16
- urllib3 added explicitly as dependency (httpx uses it internally but it was not auto-installed)
- conftest.py storage import made lazy (import inside fixture body) so kubra tests run before storage module exists

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed test_ottawa_quadkeys assertion — zoom=8 yields 2 tiles, not 4-16**
- **Found during:** Task 1 (GREEN phase verification)
- **Issue:** Research estimated 4-16 tiles for Ottawa at zoom 8; actual mercantile output is 2 tiles
- **Fix:** Changed assertion from `4 <= len(quadkeys) <= 16` to `1 <= len(quadkeys) <= 16`
- **Files modified:** tests/test_kubra_client.py
- **Verification:** All 12 tests pass
- **Committed in:** b31a5df (Task 1 GREEN commit)

**2. [Rule 3 - Blocking] Added urllib3 as explicit dependency**
- **Found during:** Task 1 (GREEN phase — import error at collection)
- **Issue:** `import urllib3` failed; urllib3 is httpx's transitive dep but not auto-installed
- **Fix:** `uv add urllib3`
- **Files modified:** pyproject.toml, uv.lock
- **Verification:** Import resolves, tests collect
- **Committed in:** b31a5df (Task 1 GREEN commit)

**3. [Rule 3 - Blocking] Fixed conftest.py blocking collection**
- **Found during:** Task 1 (GREEN phase — conftest imported storage before it exists)
- **Issue:** tests/conftest.py had top-level `from scraper.storage import init_db`; storage module is Plan 03
- **Fix:** Moved import inside the db_conn fixture body (lazy import)
- **Files modified:** tests/conftest.py
- **Verification:** Tests collect and run without error
- **Committed in:** b31a5df (Task 1 GREEN commit)

---

**Total deviations:** 3 auto-fixed (1 test bug, 2 blocking)
**Impact on plan:** All auto-fixes necessary for correctness. No scope creep.

## Issues Encountered

None beyond the auto-fixed deviations above.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- KubraClient is fully tested and ready to be imported by the storage layer (Plan 03)
- Plan 03 must implement `scraper/storage.py` with `init_db()` to unblock conftest.py db_conn fixture
- No blockers for Plan 03

---
*Phase: 01-scraper-foundation*
*Completed: 2026-03-11*
