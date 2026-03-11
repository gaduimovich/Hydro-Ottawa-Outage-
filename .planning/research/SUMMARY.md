# Project Research Summary

**Project:** Hydro Ottawa Outage Tracker
**Domain:** Polling web scraper + SQLite historical store + web analytics dashboard
**Researched:** 2026-03-11
**Confidence:** HIGH (stack, architecture) / MEDIUM (features, pitfalls)

## Executive Summary

This project is a local-first utility outage analytics tool that scrapes Hydro Ottawa's Kubra Storm Center every 15 minutes, persists outage snapshots to SQLite, and serves a historical dashboard via a lightweight Python web server. The core architecture pattern is well-established — Simon Willison's 2019 PG&E Kubra tracker validates the snapshot + junction table schema and the two-process scraper/API separation. The stack is lightweight by design: httpx for HTTP, APScheduler for polling, Flask + Chart.js for the dashboard, and stdlib sqlite3 — no message brokers, no ORMs, no async complexity.

The key differentiator of this product is what no public tool currently provides: a browsable historical record of Ottawa outages with area rankings, cause classification (planned vs unplanned), and ETR accuracy tracking. The technical value accumulates over time, which means getting the data model right in Phase 1 is more important than shipping any dashboard feature early. A wrong identity strategy for outage records (no stable composite key) will corrupt months of history and cannot be cleanly repaired.

The primary risks are all in the scraper foundation: outage identity fragmentation without a composite fingerprint, stale generation-path cache causing duplicates after restart, ETR field edge-case corruption, and scraper downtime during the major weather events the product is designed to document. All of these are known, well-understood pitfalls with clear mitigations — none are architectural surprises. Address them in Phase 1 or carry permanent technical debt that devalues the historical record.

## Key Findings

### Recommended Stack

The stack is intentionally minimal. Flask is preferred over FastAPI because the dashboard is a read-only historical query interface — FastAPI's async machinery adds nothing. APScheduler's `BackgroundScheduler` replaces a bare `while` loop without requiring Redis or Celery. Chart.js from CDN (~200KB) handles line/bar charts without a Python chart library or a frontend build pipeline. The stdlib `sqlite3` module is sufficient — SQLAlchemy ORM is explicitly not recommended for a fixed 2-table schema.

**Core technologies:**
- Python 3.12+: runtime — full type safety, performance improvements
- httpx 0.28.x: HTTP client — sync+async API, `verify=False` for SSL bypass scoped to hydroottawa.com
- APScheduler 3.x: polling scheduler — `BackgroundScheduler` with interval trigger, no Redis needed
- Flask 3.1.x: web dashboard — synchronous, minimal, right-sized for read-only historical queries
- SQLite (stdlib): storage — zero-server, single-file, WAL mode for concurrent scraper/API access
- Chart.js 4.x (CDN): frontend charts — 200KB, covers line/bar/scatter, no build pipeline
- uv: dependency management — fast resolver, replaces pip+venv, use `pyproject.toml`

**What to explicitly avoid:** BeautifulSoup4 (Kubra serves JSON, not HTML), Scrapy (overkill for single-API polling), Celery (broker dependency for one scheduled task), Dash/Streamlit (heavy bundles for simple charts), SQLAlchemy ORM (abstraction overhead for 2 tables).

### Expected Features

The dashboard's primary value is browsable history — not real-time. Features are organized around what a Ottawa resident would ask after a storm: how often does my area lose power, how long do outages last, and does Hydro Ottawa's ETR estimates reflect reality?

**Must have (table stakes):**
- Outage timeline list with date range filtering — primary interface, proves data capture is working
- Planned vs unplanned distinction (SO_ cause code detection) — immediately meaningful to residents
- Outage detail view — without it the timeline is a dead-end list
- Outage frequency chart (over time) — visual confirmation historical accumulation is working
- Area/neighbourhood ranking — the "killer feature" justifying the project's existence
- Data freshness indicator — builds trust that the scraper is running

**Should have (competitive):**
- ETR accuracy analytics — genuinely novel; no public tool tracks how often Hydro Ottawa's estimates are wrong
- Cause category filter — useful once the timeline has enough volume
- Customers affected over time — complement to outage frequency chart
- Outage duration distribution — quick win after lifecycle tracking is stable
- Persistent URL state — enables sharing specific filter views without user accounts

**Defer (v2+):**
- Outage lifecycle replay — high complexity, niche; needs months of data first
- Worst-period calendar heatmap — requires 6+ months of history to be meaningful
- Cause breakdown by area (cross-tab) — valid analytical feature, not v1 priority
- Push notifications / user accounts — enormous scope expansion; URL state handles shareability without auth
- Live outage map — Hydro Ottawa already has one; out of scope per PROJECT.md

### Architecture Approach

The recommended architecture is two separate processes sharing a single SQLite file via WAL mode: a `run_scraper.py` process that runs APScheduler and writes outage snapshots, and a `run_api.py` process that serves Flask read-only API endpoints. Running the scheduler inside the API process is an anti-pattern — multiple Uvicorn workers each spawn their own APScheduler instance, causing duplicate snapshot writes. The three-table schema (outages / snapshots / outage_snapshots) uses append-only inserts per poll cycle; outage resolution is implicit (an outage is resolved when it stops appearing in the latest snapshot, no explicit close event needed).

**Major components:**
1. Kubra Client (`scraper/kubra_client.py`) — executes the Kubra discovery chain, fetches cluster tiles, handles SSL and 404s
2. State Tracker (`scraper/state_tracker.py`) — diffs incoming markers against open outages by fingerprint, writes to DB
3. Scheduler (`scraper/scheduler.py`) — APScheduler BackgroundScheduler, 15-min interval trigger, persists last-seen generation path to SQLite
4. Database layer (`db/`) — shared schema between scraper and API; WAL mode enabled at connection time
5. API routes (`api/routes/`) — Flask read-only endpoints: /api/outages, /api/stats, /api/areas
6. Web dashboard (`web/`) — static HTML + Chart.js, no build pipeline, served by Flask's static file handler

**Build order is strict:** db schema → kubra_client → state_tracker + scheduler → api routes → web dashboard. Each layer depends on the previous; attempting to build the UI before the scraper has real data produces charts with nothing to render.

### Critical Pitfalls

1. **Outage identity fragmentation (no stable composite key)** — Design a fingerprint hash from `(start_time, cause, lat_rounded, lng_rounded)` before writing row 1. Match incoming markers against open outages by fingerprint; insert only on no-match. Corrupted history cannot be repaired retroactively.

2. **Stale generation-path cache after restart** — Persist `interval_generation_data` path to a `scraper_state` SQLite table, never in memory. Compare the full path string, not just `updatedAt`. Test: restart scraper mid-session and verify zero duplicate records.

3. **ETR field edge-case corruption** — Build a defensive parser from day one with explicit branches for ISO timestamp, `"ETR-EXP"`, `null`, and unknown fallback (store raw string in `etr_raw` column). Silent nulling destroys ETR accuracy analysis permanently.

4. **Scheduler running inside API process** — Keep `run_scraper.py` as a completely separate process. Never start APScheduler inside the Flask/Uvicorn process when multi-worker deployment is possible.

5. **Quadkey 404s treated as errors** — A 404 from a tile URL means "no outages in this tile," not a failure. Return empty list; never raise an exception or log as error.

## Implications for Roadmap

Based on research, suggested phase structure:

### Phase 1: Data Foundation
**Rationale:** Every dashboard feature is downstream of correct data capture. The scraper schema and outage identity strategy must be right before any UI work has value. The architecture's build order (db → scraper → api → web) is non-negotiable — attempting phases out of order produces untestable code or charts with no data.
**Delivers:** SQLite schema with WAL mode, Kubra HTTP client with SSL handling and 404 semantics, state tracker with fingerprint-based outage identity, APScheduler polling loop with persisted generation-path state, defensive ETR parser with unit tests.
**Addresses features:** None visible yet — this is infrastructure.
**Avoids pitfalls:** Identity fragmentation, stale cache duplicates, ETR corruption, scheduler-in-API-process, 404 mishandling, global verify=False.

### Phase 2: Scraper Validation and Data Accumulation
**Rationale:** The scraper needs to run for days/weeks before the dashboard has enough data to be useful or testable. This phase validates the data pipeline is healthy before building anything on top of it. Issues found here (duplicate records, missed outages, ETR nulls) are cheap to fix before the API layer is built.
**Delivers:** Scraper running against live Hydro Ottawa data, verified outage lifecycle tracking (new / updated / resolved), outage count and duration sanity checks, data freshness logging, cloud-readiness packaging (pyproject.toml, environment variables, documented deploy path).
**Addresses features:** Data freshness indicator, planned vs unplanned flag (SO_ detection).
**Avoids pitfalls:** Scraper downtime during events (design constraint: cloud-ready from start).

### Phase 3: API Layer
**Rationale:** Build read-only API endpoints after real scraped data exists. Designing API contracts against live data avoids building endpoints that return the wrong shape. Flask is straightforward — routes for timeline, stats, and area rankings map directly to the three-table schema.
**Delivers:** `/api/outages` (timeline + detail), `/api/stats/trends` (frequency + customers affected), `/api/areas` (neighbourhood rankings). Parameterized queries throughout — no SQL injection surface.
**Addresses features:** Outage timeline list, date range filtering, area/neighbourhood ranking.
**Uses:** Flask 3.1.x, stdlib sqlite3 with parameterized queries.

### Phase 4: Dashboard UI
**Rationale:** Build the frontend last, against real API responses. Chart.js from CDN eliminates a build pipeline. Start with the timeline list (the primary interface), add charts second, add the area ranking table third. ETR accuracy analytics requires sufficient historical depth — implement the display, but only surface the analysis once weeks of data are available.
**Delivers:** Outage timeline with filters, outage detail view, frequency chart, area ranking table, data freshness indicator, cause classification labels, responsive layout.
**Addresses features:** All P1 features; cause category filter and customers affected chart as P2 additions.
**Implements:** web/ static HTML + Chart.js, no build pipeline.

### Phase 5: Analytics and Differentiators
**Rationale:** ETR accuracy analysis requires weeks of data before it is statistically meaningful. Build it after the dashboard is validated with real users. Add persistent URL state when users request shareability. Calendar heatmap only after 6+ months of history exist.
**Delivers:** ETR accuracy analytics, outage duration distribution, persistent URL state for filter sharing, cause breakdown analysis.
**Addresses features:** All P2 features; P3 features deferred beyond v1.

### Phase Ordering Rationale

- The three-table append-only schema is the architectural anchor — everything reads from it; building the schema correctly in Phase 1 prevents cascading debt.
- The scraper accumulates irreplaceable historical data from day one of Phase 2 — every day the scraper is not running is permanent data loss.
- API before UI ensures chart endpoints are designed against real data shapes, not mocked fixtures.
- ETR accuracy analytics intentionally deferred to Phase 5 because it requires sufficient data depth to be meaningful (weeks minimum).
- Cloud-readiness is threaded into Phase 2 rather than deferred to a deployment phase, because scraper downtime during Ottawa ice storms loses the exact data the product is built to capture.

### Research Flags

Phases likely needing deeper research during planning:
- **Phase 1:** Kubra discovery chain specifics (instanceId/viewId/deploymentId URL construction, quadkey tile URL pattern with reversed-last-3-chars transform) — documented in community scrapers but worth reviewing fgregg/kubra source before implementation.
- **Phase 1:** SQLite WAL mode + concurrent process setup — straightforward but test WAL pragma timing at connection init.

Phases with standard patterns (skip research-phase):
- **Phase 3:** Flask REST API patterns are well-documented; parameterized sqlite3 queries are standard.
- **Phase 4:** Chart.js CDN integration is fully documented; no build pipeline needed.
- **Phase 5:** URL state encoding via query strings is standard web practice.

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | All versions verified against PyPI and official docs; alternatives considered and ruled out with rationale |
| Features | MEDIUM | Based on comparable project analysis (openkentuckiana, PowerOutage.us) and PROJECT.md requirements; no user research yet |
| Architecture | HIGH | Validated by Simon Willison's PG&E Kubra tracker (same domain, same schema pattern); APScheduler and Flask docs consulted |
| Pitfalls | MEDIUM | Kubra-specific pitfalls verified from 4+ community scrapers; general SQLite/scraper patterns verified from multiple sources |

**Overall confidence:** HIGH for implementation approach; MEDIUM for feature prioritization until real usage data exists.

### Gaps to Address

- **Kubra tile URL construction details:** The reversed-last-3-chars quadkey subdirectory transform needs verification against live Kubra endpoints before implementation. Review fgregg/kubra source code directly.
- **ETR format variants in live data:** The three known formats (ISO, ETR-EXP, null) are from community sources; Kubra may emit additional variants. Build the defensive parser with the unknown-fallback branch from day one.
- **Feature priority validation:** The P1/P2 feature split is based on comparable project analysis, not user research. Re-evaluate after the first real users interact with the timeline list.
- **Polling interval:** 15 minutes is standard for Kubra scrapers but ~5 minutes may be feasible (Kubra uses public CDN/S3). This decision affects data completeness and should be confirmed against observed Kubra update frequency before the scheduler is deployed.

## Sources

### Primary (HIGH confidence)
- [Simon Willison — Tracking PG&E outages](https://simonwillison.net/2019/Oct/10/pge-outages/) — schema pattern (outages/snapshots/outage_snapshots), Kubra domain validation
- [httpx PyPI page](https://pypi.org/project/httpx/) — version 0.28.1 confirmed
- [Flask release notes](https://flask.palletsprojects.com/en/stable/changes/) — version 3.1.3 confirmed Feb 2026
- [APScheduler docs](https://apscheduler.readthedocs.io/en/3.x/userguide.html) — BackgroundScheduler + interval trigger pattern
- [SQLite WAL mode docs](https://sqlite.org/wal.html) — WAL best practices, one-writer/multiple-reader semantics

### Secondary (MEDIUM confidence)
- [fgregg/kubra](https://github.com/fgregg/kubra) — Kubra discovery chain, tile URL pattern, 404 semantics
- [openkentuckiana/kubra-scraper](https://github.com/openkentuckiana/kubra-scraper) — quadkey pitfalls, comparable Datasette deployment
- [open-austin/energy-outage](https://github.com/open-austin/energy-outage) — MIN_ZOOM, tile 404 handling
- [PowerOutage.us enterprise platform](https://poweroutage.us/use-our-data) — commercial benchmark for outage analytics features
- WebSearch: Flask vs FastAPI 2025 comparison — async advantage not relevant for read-only historical queries
- WebSearch: Chart.js vs Plotly bundle size — Chart.js ~200KB vs Plotly ~3MB

### Tertiary (LOW confidence)
- [DataCapable outage event mapping](https://datacapable.com/solutions/power-outage-event-mapping/) — enterprise OMS feature reference; out of scope for consumer dashboard
- [ETAP Outage Analytics](https://etap.com/product/outage-analytics-reporting) — SAIDI/CAIFI/SAIFI utility KPIs; confirms these are out of scope

---
*Research completed: 2026-03-11*
*Ready for roadmap: yes*
