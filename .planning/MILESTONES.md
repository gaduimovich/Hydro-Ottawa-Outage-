# Milestones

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
