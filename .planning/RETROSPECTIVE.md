# Project Retrospective

*A living document updated after each milestone. Lessons feed forward into future planning.*

## Milestone: v1.1 — Analytics

**Shipped:** 2026-03-12
**Phases:** 5 | **Plans:** 11

### What Was Built
- Sub-day filter presets (1h, 6h, 12h, 1d) with analytics DB indexes
- Outage frequency, cause breakdown, and area rankings charts with cause category filtering
- Streaming CSV/JSON export (filter-aware, memory-safe)
- Duration distribution histogram with 5 time buckets
- ETR accuracy scatter chart with coverage rate and low-data guard
- Geographic Leaflet heatmap of outage hotspots
- Neighbourhood-labelled area rankings

### What Worked
- TDD approach across all phases caught API shape mismatches early
- Phase layering (stubs → real SQL → routes → UI) meant each phase built cleanly on the last
- stream_with_context from day one avoided OOM retrofitting
- Quick-fix tasks (geographic heatmap, neighbourhood labels, heatmap data fix) were handled efficiently between phases

### What Was Inefficient
- Calendar heatmap (Cal-Heatmap + D3) was built in Phase 7 then immediately replaced by geographic heatmap in quick-fix task 1 — wasted effort
- Phase 7 verification passed before quick-fix task 3 overwrote loadHeatmap(), leaving stale verification and orphaned daily-counts route
- 2 test assertions in test_analytics_routes.py went stale after post-checkpoint bucket count change — integration tests weren't updated alongside unit tests
- SUMMARY frontmatter for Phase 8 plans missing requirements_completed field

### Patterns Established
- `epoch_range_from_params()` as shared date range parser across all analytics routes
- `str.format()` with conditional `cause_clause` for optional SQL filtering
- Chart.js destroy-before-recreate pattern for filter-responsive charts
- `refreshAnalytics()` as single orchestrator for all chart reloads
- Coverage threshold pattern (ETR <30% guard) for data quality transparency

### Key Lessons
1. Quick-fix tasks that replace phase deliverables should invalidate that phase's verification — otherwise audit finds stale "passed" status
2. When changing a function's return shape post-checkpoint, grep for ALL test files asserting the old shape — not just the unit test layer
3. Geographic/spatial visualizations proved more valuable than temporal calendar views for outage data — user preference should drive visualization choices earlier

### Cost Observations
- Model mix: opus orchestrator, sonnet executors/verifiers
- Entire milestone shipped in 2 days (same pace as v1.0)
- Notable: 5 phases + 3 quick-fix tasks completed in rapid succession

---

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

| Milestone | Days | Phases | Plans | Key Change |
|-----------|------|--------|-------|------------|
| v1.0 | 1 | 3 | 7 | Initial project — established patterns |
| v1.1 | 2 | 5 | 11 | Analytics layer — TDD + layered phases |

### Cumulative Quality

| Milestone | Tests | Tech Debt Items | Scope Changes |
|-----------|-------|-----------------|---------------|
| v1.0 | ~20 | 2 | 0 |
| v1.1 | 131 | 3 | 1 (VIZN-01 calendar → geographic) |

### Top Lessons (Verified Across Milestones)

1. Verify external API assumptions against live endpoints before implementation
2. TDD catches shape mismatches early — but ALL test layers must be updated when shapes change
3. Quick-fix tasks that replace phase deliverables need verification invalidation
