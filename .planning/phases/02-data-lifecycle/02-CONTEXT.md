# Phase 2: Data Lifecycle - Context

**Gathered:** 2026-03-11
**Status:** Ready for planning

<domain>
## Phase Boundary

Continuous 15-minute polling scheduler with outage lifecycle tracking (first_seen, last_seen, resolved), ETR parsing/normalization, planned vs unplanned classification, and skip-fetch optimization when data is unchanged. No dashboard, no API — just the data pipeline running continuously and building a correct historical record.

</domain>

<decisions>
## Implementation Decisions

### Resolution Detection
- Mark outage resolved when absent from a single poll (no grace period)
- resolved_at = last poll time where the outage appeared (last_seen), not the poll that noticed it missing
- Add last_seen_snapshot_id and resolved_at columns to the outages table (schema migration)
- If a resolved outage reappears with the same fingerprint, reopen it (clear resolved_at, update last_seen) — no duplicate records

### Scheduler Entrypoint
- New file: run_scheduler.py (separate from run_scraper.py single-shot)
- run_scheduler.py imports run_once() and wraps with APScheduler BackgroundScheduler
- On non-bootstrap failure: retry once after ~60s, then wait for next cycle
- On bootstrap failure: log critical error but keep scheduler alive, retry next cycle (departure from Phase 1's strict halt — scheduler should be resilient)
- Graceful shutdown on SIGINT/SIGTERM — let current poll finish before exiting

### ETR Parsing
- Parse ETR at write time, not on read
- Add etr_type (timestamp/expired/null/unknown) and etr_timestamp (epoch, nullable) columns to outage_snapshots
- Unknown ETR formats: store as etr_type='unknown', preserve raw string, log warning
- ETR history is already implicit via the outage_snapshots junction table — no extra table needed

### Skip-Fetch Optimization
- Compare generation_path against last poll's cached value
- When unchanged: still run bootstrap + currentState + config (detect ID/config changes), but skip tile fetching
- No snapshot row created on skip, no resolution detection run
- Log skipped polls at INFO level + record metrics row with skip flag for observability
- Force a full fetch every hour (after 4 consecutive skips) as safety net against stale generation_path

### Claude's Discretion
- APScheduler configuration details (job store, executor type)
- Schema migration approach (ALTER TABLE vs recreate)
- Exact retry backoff timing for the single retry
- How to store the skip flag in scraper_metrics
- Resolution detection query strategy (batch vs per-outage)

</decisions>

<specifics>
## Specific Ideas

- Bootstrap failure in scheduler context should NOT halt the process (unlike single-run mode) — user wants resilience over safety here since the scheduler runs unattended
- Forced full fetch every hour provides a safety net the user explicitly wanted
- The single-retry-then-wait pattern for non-bootstrap errors balances responsiveness with simplicity

</specifics>

<code_context>
## Existing Code Insights

### Reusable Assets
- `run_scraper.py:run_once()` — complete single-poll pipeline, accepts db_path + client + optional conn
- `scraper/storage.py` — init_db, create_snapshot, upsert_outage, insert_outage_snapshot, record_metrics
- `scraper/state.py` — get_state/set_state for cached Kubra values (last_generation_path already stored)
- `scraper/kubra_client.py` — KubraClient with full discovery chain + BootstrapError
- `db/schema.sql` — existing schema with outages, snapshots, outage_snapshots, scraper_metrics tables

### Established Patterns
- `run_once()` owns the full pipeline; scheduler just calls it on interval
- Fingerprint-based outage identity: SHA256(start_time, cause, lat_r, lng_r)[:16]
- Metrics recorded per poll via record_metrics()
- get_state(conn, "last_generation_path") already caches generation path for skip detection

### Integration Points
- run_scheduler.py wraps run_once() — needs to handle the retry-once logic around it
- Schema needs migration: outages table gets last_seen_snapshot_id + resolved_at; outage_snapshots gets etr_type + etr_timestamp
- Resolution detection runs after tile fetch, before metrics recording
- Skip-fetch check happens after currentState returns generation_path, before tile fetch

</code_context>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 02-data-lifecycle*
*Context gathered: 2026-03-11*
