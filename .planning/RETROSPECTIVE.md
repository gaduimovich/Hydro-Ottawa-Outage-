# Project Retrospective

*A living document updated after each milestone. Lessons feed forward into future planning.*

## Milestone: v1.0 — MVP

**Shipped:** 2026-03-11
**Phases:** 3 | **Plans:** 7 | **Sessions:** ~4

### What Was Built
- Kubra V3 HTTP client with full discovery chain (bootstrap -> currentState -> config -> tiles)
- SQLite storage with WAL mode, 5 tables, outage lifecycle tracking
- 15-minute polling scheduler with skip-fetch optimization
- Flask web dashboard with timeline, date filtering, detail panels, Leaflet maps, dark mode

### What Worked
- Single-day execution from project init to shipped milestone — tight scope paid off
- Two-process architecture (scraper + API) kept concerns cleanly separated
- TDD approach caught Kubra API structure mismatches early (tile URL pattern, layer filtering)
- Phase-by-phase execution built naturally on prior work without rework

### What Was Inefficient
- Initial Kubra tile URL assumptions were wrong (reversed-last-3-chars) — required live debugging mid-phase
- CLUSTER vs thematic layer distinction not discovered until live testing — could have been caught in research

### Patterns Established
- httpx with scoped `verify=False` for problematic SSL certs
- File-based SQLite in tests (WAL doesn't work with `:memory:`)
- Flask app factory with `db_path` injection for testability
- Fingerprint-based outage identity (start_time + cause + lat + lng)

### Key Lessons
1. Always verify Kubra API assumptions against live endpoints before coding — the docs/examples can be outdated
2. Keep scraper and web server as separate processes sharing SQLite via WAL — simpler than in-process coordination

### Cost Observations
- Model mix: primarily opus for execution
- Sessions: ~4
- Notable: entire MVP shipped in a single day due to tight scope and clear requirements

---

## Cross-Milestone Trends

### Process Evolution

| Milestone | Sessions | Phases | Key Change |
|-----------|----------|--------|------------|
| v1.0 | ~4 | 3 | Initial project — established patterns |

### Cumulative Quality

| Milestone | Tests | Coverage | Zero-Dep Additions |
|-----------|-------|----------|-------------------|
| v1.0 | ~20 | — | 5 (httpx, mercantile, apscheduler, flask, pytest-httpx) |

### Top Lessons (Verified Across Milestones)

1. Verify external API assumptions against live endpoints before implementation
