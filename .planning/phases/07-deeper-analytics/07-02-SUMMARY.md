---
phase: 07-deeper-analytics
plan: 02
subsystem: ui
tags: [chart.js, cal-heatmap, d3, histogram, heatmap, analytics, dashboard]

# Dependency graph
requires:
  - phase: 07-01
    provides: /api/analytics/duration-histogram and /api/analytics/daily-counts API routes
provides:
  - Duration histogram (5-bucket Chart.js bar chart) in dashboard analytics section
  - Calendar heatmap (Cal-Heatmap with sqrt color scale) in dashboard analytics section
  - Both charts respond to cause filter and date range changes
affects: [08-etr-accuracy]

# Tech tracking
tech-stack:
  added:
    - D3 v7 (CDN, Cal-Heatmap dependency)
    - Cal-Heatmap 4.2.4 (CDN, calendar heatmap)
  patterns:
    - destroy-before-recreate for Chart.js instances (already established, extended to histogram)
    - CalHeatmap instance guard (if check before destroy) before repaint
    - loadHistogram/loadHeatmap wired into refreshAnalytics() alongside existing chart loaders
    - Histogram bucket split at <5m/5m-1h boundary for short-outage resolution

key-files:
  created: []
  modified:
    - dashboard/templates/dashboard/index.html

key-decisions:
  - "Duration histogram uses 5 buckets (<5m, 5m-1h, 1-4h, 4-12h, 12h+) — original plan had 4, split after visual review revealed most outages are very short"
  - "duration_histogram uses COALESCE(end_time, current_epoch) so ongoing outages count in correct bucket rather than being silently excluded"
  - "Analytics charts refresh on pushState/popstate date range change — fix ensures date preset changes trigger chart reload"

patterns-established:
  - "Cal-Heatmap: guard instance with if(calHeatmapInstance) before destroy() — instance is null on first render"
  - "Histogram bucket split: <5m boundary useful for distinguishing blips from real outages"

requirements-completed: [ANLY-04, VIZN-01]

# Metrics
duration: ~45min
completed: 2026-03-12
---

# Phase 07 Plan 02: Duration Histogram and Calendar Heatmap Summary

**Chart.js duration histogram (5 buckets, including ongoing outages) and Cal-Heatmap calendar heatmap with sqrt color scale added to dashboard analytics section, with three post-checkpoint fixes applied after visual review.**

## Performance

- **Duration:** ~45 min
- **Completed:** 2026-03-12
- **Tasks:** 2 (1 auto + 1 checkpoint:human-verify)
- **Files modified:** 1

## Accomplishments

- Duration histogram renders 5 buckets (<5m, 5m-1h, 1-4h, 4-12h, 12h+) from /api/analytics/duration-histogram
- Calendar heatmap renders via Cal-Heatmap with sqrt Blues color scale and null=blank for days with no scraper data
- Both charts update on cause filter and date range changes
- User visually verified and approved at checkpoint

## Task Commits

1. **Task 1: Add CDN dependencies, histogram chart, and calendar heatmap to index.html** - `8a12b51` (feat)
2. **Task 2: Visual verification — user approved** - checkpoint approved (no commit; approval recorded here)

Post-checkpoint fixes (applied after user review):
- `453d7a5` — Split 0-1h histogram bucket into <5m and 5m-1h (Rule 1 - Bug/UX: 4 buckets lost short-outage resolution)
- `f779899` — Include ongoing outages in duration histogram via COALESCE(end_time, current_epoch) (Rule 1 - Bug: ongoing outages were silently excluded)
- `332e127` — Refresh analytics charts on date range change (Rule 1 - Bug: pushState-based preset changes did not trigger chart reload)

## Files Created/Modified

- `dashboard/templates/dashboard/index.html` - Added CDN tags (D3, Cal-Heatmap), histogram canvas, heatmap container, loadHistogram(), loadHeatmap(), wired into refreshAnalytics()

## Decisions Made

- Split 0-1h bucket into <5m and 5m-1h after visual inspection showed most outages are very short — 5 buckets now give better resolution
- COALESCE(end_time, strftime('%s','now')) in histogram query so active outages count in the correct bucket
- Charts wired to pushState/popstate event so date range presets (which use history.pushState) trigger a reload

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Split 0-1h histogram bucket into <5m and 5m-1h**
- **Found during:** Post-checkpoint visual review
- **Issue:** Single 0-1h bucket hid the fact that most outages are very short (<5 minutes), making the chart less informative
- **Fix:** Added a <5m bucket and renamed the former 0-1h bucket to 5m-1h; API and frontend both updated
- **Committed in:** `453d7a5`

**2. [Rule 1 - Bug] Ongoing outages excluded from duration histogram**
- **Found during:** Post-checkpoint review
- **Issue:** duration_histogram query filtered out outages with NULL end_time, causing active outages to disappear from counts
- **Fix:** Wrapped end_time in COALESCE(end_time, strftime('%s','now')) so current epoch is used for ongoing outages
- **Committed in:** `f779899`

**3. [Rule 1 - Bug] Analytics charts did not refresh on date range preset change**
- **Found during:** Post-checkpoint user testing
- **Issue:** Date range presets use history.pushState which does not trigger a page reload; chart refresh was only wired to explicit filter form events
- **Fix:** Added popstate/pushState listener so analytics charts reload when the URL date params change
- **Committed in:** `332e127`

---

**Total deviations:** 3 auto-fixed (all Rule 1 - Bug)
**Impact on plan:** All three fixes are correctness improvements discovered during visual verification. No scope creep.

## Issues Encountered

None beyond the three bugs caught during visual review and fixed post-checkpoint.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Both ANLY-04 and VIZN-01 requirements satisfied
- Dashboard analytics section now has frequency chart, cause breakdown, area rankings, duration histogram, and calendar heatmap
- Phase 08 (ETR accuracy) can begin; blocker noted in STATE.md: ETR data coverage must be measured before planning

---
*Phase: 07-deeper-analytics*
*Completed: 2026-03-12*
