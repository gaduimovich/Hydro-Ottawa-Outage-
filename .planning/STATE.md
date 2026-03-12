---
gsd_state_version: 1.0
milestone: v1.1
milestone_name: Analytics
status: completed
stopped_at: Checkpoint 08-02 Task 2 — awaiting human visual verification
last_updated: "2026-03-12T06:03:14.000Z"
last_activity: "2026-03-12 - Completed quick task 2: Fix area rankings chart to use human-readable neighbourhood names"
progress:
  total_phases: 5
  completed_phases: 4
  total_plans: 11
  completed_plans: 10
  percent: 100
---

# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-03-11)

**Core value:** Reliable, continuous capture of individual outage events so no outage data is lost
**Current focus:** Phase 4 — Analytics Foundation

## Current Position

Phase: 08-etr-accuracy
Plan: 2 of 2 (checkpoint — awaiting human verify)
Status: Checkpoint — visual verification pending
Last activity: 2026-03-12 - Completed 08-02 Task 1: ETR accuracy scatter chart and 2-column layout

Progress: [█████████░] 90% (phase 08)

## Performance Metrics

**Velocity:**
- Total plans completed: 7 (from v1.0)
- Average duration: —
- Total execution time: —

## Accumulated Context

### Decisions

See PROJECT.md Key Decisions table.

Recent decisions affecting v1.1:
- All aggregation in SQLite (no new Python packages) — keep stack minimal
- Cal-Heatmap 4.2.4 via CDN only — no npm build step, analytics page only
- Export uses `stream_with_context` from day one — never retrofit OOM fix
- ETR accuracy chart requires data quality validation before building — may not ship if coverage < 30%
- [Phase 04-analytics-foundation]: cause_filter_options performs real SELECT DISTINCT query from Phase 4 (trivially simple, no shape ambiguity)
- [Phase 04-analytics-foundation]: Sub-day preset tests written to test_analytics_indexes.py (not test_analytics_queries.py) — existing file is Phase 5 stub with broken import
- [Phase 05-core-charts]: Use snapshots.scraped_at BETWEEN for epoch range filtering (not outages.start_time which is TEXT)
- [Phase 05-core-charts]: str.format() with cause_clause placeholder for conditional SQL in analytics queries
- [Phase 05-core-charts]: Analytics routes reuse epoch_range_from_params from queries.py — no new date parsing logic
- [Phase 05-core-charts]: Cause param normalization: request.args.get('cause') or None — empty string becomes None, prevents accidental WHERE clause match
- [Phase 05-core-charts]: Chart.js 4 via CDN, destroy-before-recreate pattern, empty cause param omitted
- [Phase 06-data-export]: get_db() called inside generator function — prevents Flask app context teardown during streaming
- [Phase 06-data-export]: JSON streaming format: yield open bracket + comma-prefixed row objects + close bracket — valid JSON array without buffering all rows
- [Phase 06-data-export]: window.location.href used for export downloads — Content-Disposition:attachment handles browser save dialog
- [Phase 06-data-export]: exportData() omits empty cause param to prevent accidental blank WHERE clause match
- [Phase 07-deeper-analytics]: daily_outage_counts: cause filter in JOIN ON not WHERE ensures zero-outage days still appear with count=0
- [Phase 07-deeper-analytics]: duration_histogram: Python ordered list + dict.get() for fixed bucket order — SQLite GROUP BY ordering unreliable for CASE aliases
- [Phase 07-deeper-analytics]: Histogram bucket split: <5m / 5m-1h / 1-4h / 4-12h / 12h+ (5 buckets) reveals short-outage distribution
- [Phase 07-deeper-analytics]: COALESCE(end_time, strftime('%s','now')) in histogram so ongoing outages count in correct bucket
- [Phase 07-deeper-analytics]: Analytics charts wired to pushState/popstate so date range presets trigger chart reload
- [Phase 08-etr-accuracy]: etr_accuracy() uses two separate COUNT queries for denominator (any etr_type) and numerator (etr_type='timestamp') — keeps coverage math clean
- [Phase 08-etr-accuracy]: Points query uses MAX(snapshot_id) correlated subquery consistent with existing export query pattern
- [Phase 08-etr-accuracy]: ETR scatter reference diagonal is second type:line dataset — avoids chartjs-plugin-annotation CDN dependency
- [Phase 08-etr-accuracy]: maxVal for reference line computed dynamically with 1.1x buffer so line always extends past all data points

### Pending Todos

None.

### Blockers/Concerns

- [Phase 8]: ETR data coverage is unknown — must run coverage query against production `outages.db` before planning Phase 8
- [Phase 5]: Cause code vocabulary (human-readable labels for e.g. "OH_TREE") needs DB audit before cause filter dropdown is built
- [Phase 5]: Area label strategy (grid labels vs. approximate district names) needs UX decision before area rankings ship

### Quick Tasks Completed

| # | Description | Date | Commit | Status | Directory |
|---|-------------|------|--------|--------|-----------|
| 1 | Replace calendar heatmap with Leaflet geographic heatmap | 2026-03-12 | f6c43b7 | | [1-replace-calendar-heatmap-with-leaflet-ge](./quick/1-replace-calendar-heatmap-with-leaflet-ge/) |
| 2 | Fix area rankings chart to use human-readable neighbourhood names | 2026-03-12 | e0e9a47 | Verified | [2-fix-area-rankings-chart-to-use-human-rea](./quick/2-fix-area-rankings-chart-to-use-human-rea/) |
| 3 | Fix heatmap not showing data after area rankings change | 2026-03-12 | b5eb78b | Verified | [3-fix-heatmap-not-showing-data-after-area-](./quick/3-fix-heatmap-not-showing-data-after-area-/) |

## Session Continuity

Last session: 2026-03-12T05:42:33.467Z
Stopped at: Completed 08-01-PLAN.md
Resume file: None
