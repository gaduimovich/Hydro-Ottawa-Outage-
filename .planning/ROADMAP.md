# Roadmap: Hydro Ottawa Outage Tracker

## Overview

Start by building a working Kubra HTTP client and SQLite schema that correctly captures raw outage markers (Phase 1). Layer in the polling scheduler, outage lifecycle tracking, ETR parsing, and planned/unplanned detection so the scraper accumulates a clean historical record (Phase 2). Once real data exists, build the Flask API and web dashboard to make that history browsable (Phase 3).

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Scraper Foundation** - Kubra discovery chain, HTTP client, SQLite schema, raw outage storage (completed 2026-03-11)
- [x] **Phase 2: Data Lifecycle** - Polling scheduler, outage lifecycle tracking, ETR parsing, planned/unplanned classification (completed 2026-03-11)
- [x] **Phase 3: Dashboard** - Flask API endpoints and web UI for browsing historical outage data (completed 2026-03-11)

## Phase Details

### Phase 1: Scraper Foundation
**Goal**: A working Kubra HTTP client that fetches live outage markers and stores raw data in SQLite
**Depends on**: Nothing (first phase)
**Requirements**: SCRP-01, SCRP-02, SCRP-03, SCRP-04, SCRP-05, SCRP-10, SCRP-11
**Success Criteria** (what must be TRUE):
  1. Running the scraper against live Hydro Ottawa endpoints fetches actual outage marker rows into SQLite
  2. The SQLite database exists with WAL mode enabled and contains raw Kubra field values verbatim
  3. SSL errors from outages.hydroottawa.com are suppressed without affecting kubra.io requests; tile 404s return empty results without raising exceptions
  4. Stable values (instanceId, viewId, deploymentId, report UUIDs) are cached in a scraper_state table and reused across runs
**Plans:** 3/3 plans complete

Plans:
- [ ] 01-01-PLAN.md — Project scaffolding, SQLite schema, storage and state modules
- [ ] 01-02-PLAN.md — Kubra HTTP client (discovery chain + tile fetching)
- [ ] 01-03-PLAN.md — Scraper entrypoint wiring + live verification

### Phase 2: Data Lifecycle
**Goal**: The scraper runs continuously on a 15-minute schedule and builds a correct historical record of outage events
**Depends on**: Phase 1
**Requirements**: SCRP-06, SCRP-07, SCRP-08, SCRP-09
**Success Criteria** (what must be TRUE):
  1. The scraper polls every 15 minutes and skips fetch when the data generation path is unchanged
  2. An outage that appears, updates, and disappears across multiple polls has a single database record with correct first_seen, last_seen, and resolved timestamps
  3. ETR values are stored and readable for all three Kubra formats: ISO timestamp, "ETR-EXP", and null
  4. Outages with SO_ cause codes are flagged as planned; all others are flagged as unplanned
**Plans:** 2/2 plans complete

Plans:
- [ ] 02-01-PLAN.md — Schema migration, ETR parser, lifecycle tracking, skip-fetch optimization
- [ ] 02-02-PLAN.md — APScheduler-based continuous polling entrypoint

### Phase 3: Dashboard
**Goal**: Users can browse the historical outage record through a web interface
**Depends on**: Phase 2
**Requirements**: DASH-01, DASH-02, DASH-03, DASH-04, DASH-05
**Success Criteria** (what must be TRUE):
  1. User can load the dashboard in a browser and see a chronological list of past outages
  2. User can filter the timeline to 7d, 30d, 90d, 1y, or a custom date range and see only matching outages
  3. User can click an outage and see its cause, crew status, ETR, duration, location, and customers affected
  4. User can see when the scraper last ran successfully (data freshness indicator visible on every page)
  5. User can tell at a glance whether an outage is planned or unplanned from the timeline
**Plans:** 2/2 plans complete

Plans:
- [ ] 03-01-PLAN.md — Flask API backend (app factory, query helpers, JSON endpoints, tests)
- [ ] 03-02-PLAN.md — Dashboard UI template (Jinja2 + vanilla JS) and Flask entry point

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Scraper Foundation | 3/3 | Complete   | 2026-03-11 |
| 2. Data Lifecycle | 2/2 | Complete   | 2026-03-11 |
| 3. Dashboard | 2/2 | Complete   | 2026-03-11 |
