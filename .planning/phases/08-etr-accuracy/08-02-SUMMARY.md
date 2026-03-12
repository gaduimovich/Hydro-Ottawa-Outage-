---
phase: 08-etr-accuracy
plan: 02
subsystem: analytics-frontend
tags: [etr, analytics, chart.js, scatter, frontend]
dependency_graph:
  requires: [etr_accuracy_route]
  provides: [etr_accuracy_scatter_chart, 2col_histogram_etr_layout]
  affects: [dashboard/templates/dashboard/index.html]
tech_stack:
  added: []
  patterns: [destroy-before-recreate, mixed-type-datasets, coverage-guard-js]
key_files:
  created: []
  modified:
    - dashboard/templates/dashboard/index.html
decisions:
  - "loadEtrAccuracy() wired into refreshAnalytics() so cause filter and date range filter both trigger reload"
  - "Reference diagonal line as second type:line dataset avoids chartjs-plugin-annotation dependency"
  - "maxVal computed dynamically with 1.1x buffer so reference line always extends past all data points"
  - "M=0 empty state shown before coverage pct check to avoid division by zero"
metrics:
  duration: ~2 minutes
  completed: 2026-03-12
  tasks_completed: 2
  files_modified: 1
---

# Phase 8 Plan 02: ETR Accuracy Frontend Summary

**One-liner:** Chart.js 4 scatter chart with dashed diagonal reference line, coverage subtitle, low-coverage fallback card, and 2-column layout alongside duration histogram.

## What Was Built

Added the ETR accuracy scatter chart to `dashboard/templates/dashboard/index.html` with full filter integration and responsive layout.

### Layout Change

Duration histogram converted from full-width `<div>` to left column of a `grid grid-cols-1 md:grid-cols-2 gap-6 mt-6` grid. ETR accuracy card is the right column.

### ETR Accuracy Card

- Title "ETR Accuracy" with `(?)` info tooltip: "Uses last recorded ETR before resolution"
- `<p id="etr-coverage-text">` populated by JS with "Coverage: N of M outages (X%)"
- `<div id="etr-accuracy-container">` with `<canvas id="etr-accuracy-chart">` — hidden on low coverage
- `<div id="etr-low-coverage" class="hidden">` — shown when coverage < 30% with encouraging message

### loadEtrAccuracy() Function

- Builds query params from `getUrlParams()` + `cause-select` value (same pattern as `loadHistogram`)
- Fetches from `/api/analytics/etr-accuracy`
- Branches: M=0 (empty state), pct < 30 (low-coverage card), else chart
- Destroys existing chart via `charts.etrAccuracy?.destroy()`
- Creates Chart.js scatter with two datasets: indigo scatter points + dashed diagonal reference line
- `maxVal` computed dynamically: `Math.ceil(Math.max(...points) * 1.1)` with fallback to 1
- Tooltip callback returns null for reference line dataset (index 1) to suppress its tooltip
- Wired into `refreshAnalytics()` alongside `loadHistogram()` and `loadHeatmap()`

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Add ETR accuracy scatter chart and 2-column layout | d58d46a | dashboard/templates/dashboard/index.html |

## Checkpoint Complete

Task 2 (visual verification) — approved by user. All 10 visual checks passed:
- Duration histogram and ETR accuracy chart side-by-side on desktop
- Scatter points with dashed diagonal reference line visible
- Coverage subtitle showing "Coverage: N of M outages (X%)"
- Hover tooltips show cause, date, predicted/actual hours, error magnitude
- Info icon (?) tooltip displays "Uses last recorded ETR before resolution"
- Cause filter dropdown refreshes chart correctly
- Date range preset changes refresh chart correctly
- Mobile width: charts stack vertically

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Plan verify command used wrong route `/` instead of `/dashboard`**
- **Found during:** Task 1 verification
- **Issue:** `create_app()` requires `db_path` argument and dashboard is at `/dashboard`, not `/`; the plan's verify command would 404
- **Fix:** Verified using `/dashboard` route — confirmed `etr-accuracy-chart` and `loadEtrAccuracy` present; all 131 tests still pass
- **Files modified:** None (template content was correct)
- **Commit:** N/A (no code change needed)

## Verification

Full test suite: 131 passed, 0 failed.

```
uv run pytest -x -q
131 passed, 2 warnings in 2.75s
```

Template content verified:
- `etr-accuracy-chart` canvas present in `/dashboard` response
- `loadEtrAccuracy` function present in `/dashboard` response

## Self-Check: PASSED

- `/Users/gduimovi/dev/hydroOttawa/dashboard/templates/dashboard/index.html` — contains `etr-accuracy-chart`, `loadEtrAccuracy`, `etr-coverage-text`, `etr-low-coverage`
- Commit d58d46a exists on main branch
