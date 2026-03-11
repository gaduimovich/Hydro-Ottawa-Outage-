---
status: complete
phase: 02-data-lifecycle
source: [02-01-SUMMARY.md, 02-02-SUMMARY.md]
started: 2026-03-11T21:30:00Z
updated: 2026-03-11T21:45:00Z
---

## Current Test

[testing complete]

## Tests

### 1. Cold Start Smoke Test
expected: Kill any running scraper/scheduler. Delete outages.db (or use a fresh path). Run `python run_scraper.py` once. It should: boot without errors, run the 002_lifecycle migration (adding resolved_at, etr_type, etr_timestamp, last_seen_snapshot_id, skipped columns), fetch live data from Kubra, and insert outages + snapshots into the database. Verify with: `sqlite3 outages.db "PRAGMA table_info(outages);"` — should show the new columns.
result: pass

### 2. ETR Parsing
expected: After a scraper run, check `sqlite3 outages.db "SELECT etr_type, etr_timestamp FROM outage_snapshots LIMIT 10;"`. Each snapshot should have an etr_type value (one of: null, expired, timestamp, unknown) and etr_timestamp (epoch integer or NULL for null/unknown types). No errors in scraper logs about ETR parsing.
result: pass

### 3. Skip-Fetch Optimization
expected: Run `python run_scraper.py` twice in quick succession (within seconds). The second run should log that it's skipping the fetch (generation_path unchanged) and return early. Check `sqlite3 outages.db "SELECT skipped FROM scraper_metrics ORDER BY id DESC LIMIT 2;"` — second row should show skipped=1.
result: pass

### 4. Resolution Detection
expected: After a normal scraper run with active outages, if any previously-seen outages disappear from the Kubra feed on a subsequent run, they should get `resolved_at` set. Verify: `sqlite3 outages.db "SELECT fingerprint, resolved_at FROM outages WHERE resolved_at IS NOT NULL;"` should show resolved outages (if any have disappeared between runs). If all outages persist, this can be verified by checking detect_resolutions() runs without error in the logs.
result: skipped
reason: Can't test right now — requires outage churn between runs

### 5. Outage Reopen Semantics
expected: If a previously-resolved outage reappears in the Kubra feed, its `resolved_at` should be cleared back to NULL and `last_seen_snapshot_id` updated. This is hard to test manually without outage churn — verify the upsert_outage ON CONFLICT logic by checking logs show no errors during a normal run, and that `sqlite3 outages.db "SELECT COUNT(*) FROM outages WHERE resolved_at IS NULL;"` shows currently-active outages.
result: issue
reported: "I see nothing"
severity: major

### 6. Scheduler Continuous Polling
expected: Run `python run_scheduler.py --db outages.db`. It should: immediately perform a first poll (not wait 15 minutes), log the poll result, then show the scheduler is running and waiting for the next interval. You should see log output like poll completion within the first few seconds.
result: pass

### 7. Scheduler Graceful Shutdown
expected: While run_scheduler.py is running, press Ctrl+C (SIGINT). The scheduler should shut down cleanly — log a shutdown message, wait for any in-progress job to finish, and exit with code 0. No tracebacks or unhandled exceptions.
result: pass

## Summary

total: 7
passed: 5
issues: 1
pending: 0
skipped: 1

## Gaps

- truth: "Active outages should be visible with resolved_at IS NULL after a scraper run"
  status: failed
  reason: "User reported: I see nothing"
  severity: major
  test: 5
  root_cause: ""
  artifacts: []
  missing: []
  debug_session: ""
