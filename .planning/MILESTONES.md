# Milestones

## v1.1 Analytics (Shipped: 2026-03-12)

**Phases completed:** 5 phases, 11 plans
**Files changed:** 54 (+8,456 lines) | **Lines of code:** ~5,000 Python
**Timeline:** 2026-03-11 → 2026-03-12 (2 days)
**Git range:** `23b58bc` → `15da067`

**Key accomplishments:**
- Sub-day filter presets (1h, 6h, 12h, 1d) with analytics DB indexes on cause, resolved_at, etr_timestamp
- Outage frequency, cause breakdown, and area rankings charts with Chart.js and cause category filtering
- Streaming CSV/JSON export endpoints (filter-aware, memory-safe via stream_with_context)
- Duration distribution histogram with 5 time buckets and ongoing outage support
- ETR accuracy scatter chart with coverage rate indicator and low-data guard (<30% threshold)
- Geographic Leaflet heatmap of outage hotspots with neighbourhood-labelled area rankings

**Scope change:**
- VIZN-01 updated from calendar heatmap to geographic heatmap — more useful for spatial analysis

**Tech debt:**
- Orphaned `/api/analytics/daily-counts` route (calendar heatmap backend, no UI consumer)
- Stale test assertions in test_analytics_routes.py (bucket count 4→5)
- Stale docstring in analytics_queries.py referencing hardcoded stubs

---

## v1.0 MVP (Shipped: 2026-03-11)

**Phases completed:** 3 phases, 7 plans, 12 tasks
**Files changed:** 66 | **Lines of code:** 3,179 Python
**Timeline:** 2026-03-11 (single day)
**Git range:** initial commit → `01ea9b2`

**Key accomplishments:**
- Kubra V3 discovery chain and HTTP client fetching live outage markers from cluster tiles
- SQLite schema with WAL mode storing raw Kubra data verbatim across 5 tables
- 15-minute polling scheduler with skip-fetch optimization and outage lifecycle tracking
- ETR parser handling ISO timestamps, ETR-EXP, and null formats
- Planned vs unplanned outage classification via SO_ cause codes
- Flask web dashboard with timeline, date filtering, detail panels, Leaflet maps, and dark mode

**Tech debt:**
- Unused `init_db` import in `dashboard/queries.py`
- `datetime.utcnow()` deprecation warnings in test files

---
