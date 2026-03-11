---
phase: 03-dashboard
plan: 01
subsystem: api
tags: [flask, sqlite, python, rest-api, pagination]

requires:
  - phase: 02-data-lifecycle
    provides: scraper_metrics table with error_count/recorded_at for freshness; outages + outage_snapshots with resolved_at, is_planned, etr_type columns

provides:
  - Flask app factory (create_app) serving JSON API on top of outages.db
  - GET /api/timeline — paginated, filterable outage list with is_planned
  - GET /api/outage/<fp> — single outage detail with latest snapshot data
  - GET /api/freshness — last successful scrape epoch from scraper_metrics
  - GET /dashboard — HTML page (placeholder, full UI in Plan 02)
  - 17 integration tests covering all endpoint behaviors and edge cases

affects: [03-02-ui, run_api.py entrypoint]

tech-stack:
  added: [flask==3.1.x, werkzeug, jinja2, itsdangerous, blinker]
  patterns:
    - Flask app factory pattern with create_app(db_path)
    - Per-request SQLite connection via flask.g + teardown_appcontext
    - Parameterized SQL queries (? placeholders) — never f-string user input
    - epoch_range_from_params() — preset + custom date range parsing
    - format_duration() — human-readable resolved/ongoing duration strings

key-files:
  created:
    - dashboard/__init__.py
    - dashboard/queries.py
    - dashboard/routes.py
    - dashboard/templates/dashboard/index.html
    - tests/test_dashboard.py
  modified:
    - pyproject.toml (added flask dependency)
    - uv.lock

key-decisions:
  - "Flask app factory pattern — create_app(db_path) injects DB path so tests can use tmp_path DB"
  - "Per-request SQLite via flask.g — avoids shared connection state across requests"
  - "epoch_range_from_params() raises ValueError on invalid input — routes return 400"
  - "get_timeline_page() fetches page_size+1 rows to detect has_next without COUNT(*)"
  - "Minimal HTML template placeholder for /dashboard — full UI deferred to Plan 02"

patterns-established:
  - "Pattern 1: Flask blueprint in dashboard/routes.py imports from .queries — all DB access through queries module"
  - "Pattern 2: SQL JOINs use MAX(snapshot_id) subquery to get latest outage_snapshot data"

requirements-completed: [DASH-01, DASH-02, DASH-04, DASH-05]

duration: 7min
completed: 2026-03-11
---

# Phase 3 Plan 01: Flask API Backend Summary

**Flask JSON API for outage timeline, detail, and freshness with per-request SQLite via flask.g, 17 integration tests covering pagination, date presets, custom ranges, is_planned, and freshness queries**

## Performance

- **Duration:** 7 min
- **Started:** 2026-03-11T22:14:29Z
- **Completed:** 2026-03-11T22:16:32Z
- **Tasks:** 2 (executed as one TDD cycle)
- **Files modified:** 7

## Accomplishments
- Flask app factory with per-request SQLite connection management
- /api/timeline: paginated (has_next detection without COUNT(*)), filterable by preset (7d/30d/90d/1y) or custom date range, includes is_planned per DASH-05
- /api/outage/<fp>: single outage with latest snapshot join, duration string, 404 on miss
- /api/freshness: MAX(recorded_at) WHERE error_count=0, returns None for empty DB
- 17 integration tests passing: all DASH-01, DASH-02, DASH-04, DASH-05 behaviors covered

## Task Commits

Each task was committed atomically:

1. **Task 1+2: Flask app factory, query helpers, API routes, and integration tests** - `9040ef8` (feat)

## Files Created/Modified
- `dashboard/__init__.py` — create_app() factory, blueprint registration, teardown_appcontext
- `dashboard/queries.py` — get_db, epoch_range_from_params, format_duration, get_timeline_page, get_outage_detail, get_freshness
- `dashboard/routes.py` — dashboard_bp Blueprint with /dashboard, /api/timeline, /api/outage/<fp>, /api/freshness
- `dashboard/templates/dashboard/index.html` — minimal HTML placeholder for /dashboard route
- `tests/test_dashboard.py` — 17 tests: pagination, date filtering, is_planned, freshness, 404, format_duration unit tests
- `pyproject.toml` — added flask>=3.1 dependency
- `uv.lock` — lockfile updated with flask and its transitive deps

## Decisions Made
- Flask app factory pattern with `create_app(db_path)` so tests can inject a tmp_path DB without global state
- Per-request SQLite connection via `flask.g` + `teardown_appcontext` — thread-safe with WAL mode
- `get_timeline_page` fetches `page_size + 1` rows to determine `has_next` without an extra COUNT(*) query
- Minimal HTML placeholder for `/dashboard` — prevents 500 error in tests while full UI is deferred to Plan 02

## Deviations from Plan

None — plan executed exactly as written.

## Issues Encountered
- Flask was not in pyproject.toml — added via `uv add flask` before implementation (Rule 3 — blocking dependency)

## Next Phase Readiness
- All three JSON API endpoints tested and committed — Plan 02 (UI templates) can consume them immediately
- `from dashboard import create_app` works; app binds to any SQLite path
- Full test suite (66 tests) passes — no regressions

---
*Phase: 03-dashboard*
*Completed: 2026-03-11*
