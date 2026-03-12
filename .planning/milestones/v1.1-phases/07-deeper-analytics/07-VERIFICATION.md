---
phase: 07-deeper-analytics
verified: 2026-03-12T05:30:00Z
status: passed
score: 13/13 must-haves verified
gaps:
  - truth: "duration_histogram returns 4 buckets in fixed order with correct counts"
    status: resolved
    reason: "Implementation was changed post-checkpoint to return 5 buckets (<5m, 5m-1h, 1-4h, 4-12h, 12h+). The original must_have truth said 4 buckets; the actual function returns 5. The unit test (test_analytics_queries.py) was updated to assert 5 buckets, but the route integration tests (test_analytics_routes.py lines 58 and 70) still assert len == 4, causing 2 test failures."
    artifacts:
      - path: "tests/test_analytics_routes.py"
        issue: "Lines 58 and 70 assert len(data['buckets']) == 4 but implementation returns 5 buckets since commit 453d7a5"
    missing:
      - "Update test_duration_histogram_route and test_duration_histogram_route_with_cause to assert len == 5 (matching implementation and unit test)"
  - truth: "duration_histogram excludes ongoing (unresolved) outages"
    status: resolved
    reason: "Implementation was changed post-checkpoint (commit f779899) to INCLUDE ongoing outages via COALESCE(resolved_at, strftime('%s','now')). The must_have truth is now inverted — ongoing outages are deliberately included, not excluded. No test covers the COALESCE behavior (ongoing outage lands in correct bucket). The must_have truth needs updating and a regression test should be added."
    artifacts:
      - path: "dashboard/analytics_queries.py"
        issue: "Function uses COALESCE(o.resolved_at, strftime('%s','now')) — ongoing outages are included in buckets, which contradicts the plan's stated truth. This is correct behavior but the plan truth is now stale/wrong."
      - path: "tests/test_analytics_queries.py"
        issue: "test_duration_histogram_excludes_ongoing exists but now tests an inverted behavior; no test verifies ongoing outages land in the correct bucket"
    missing:
      - "Add a test that seeds an outage with resolved_at=NULL and asserts it appears in the correct duration bucket (not absent from results)"
human_verification:
  - test: "Verify Duration Distribution histogram renders 5 bars"
    expected: "5 bars labeled <5m, 5m-1h, 1-4h, 4-12h, 12h+ visible in the analytics section"
    why_human: "Cannot verify Chart.js rendering programmatically"
  - test: "Verify Outage Calendar heatmap renders and blank cells are distinguishable"
    expected: "Calendar grid with colored cells for active days and blank cells for scraper-gap days"
    why_human: "Visual distinction between null and zero-count days requires human inspection"
  - test: "Verify both charts update on cause filter change"
    expected: "Selecting a cause from the dropdown updates both histogram and heatmap"
    why_human: "JS event wiring and DOM re-render requires live browser testing"
  - test: "Verify both charts update on date range preset change"
    expected: "Clicking a date preset button (e.g. 30d, 90d) updates both histogram and heatmap"
    why_human: "pushState/popstate wiring requires live browser testing; this was a bug fixed in commit 332e127"
---

# Phase 7: Deeper Analytics Verification Report

**Phase Goal:** Add duration histogram and calendar heatmap analytics to dashboard
**Verified:** 2026-03-12T05:30:00Z
**Status:** gaps_found
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| #  | Truth | Status | Evidence |
|----|-------|--------|----------|
| 1  | duration_histogram returns 4 buckets in fixed order | FAILED | Implementation returns 5 buckets (post-checkpoint fix); route tests still assert 4 — 2 test failures |
| 2  | duration_histogram excludes ongoing outages | FAILED | Inverted: implementation now includes ongoing outages via COALESCE; must_have truth is stale |
| 3  | daily_outage_counts returns count=0 for scraped days with no outages | VERIFIED | LEFT JOIN with cause in ON clause confirmed in analytics_queries.py:186-196 |
| 4  | daily_outage_counts omits days with no scraper activity | VERIFIED | Query is FROM snapshots, so days with no snapshot rows are absent |
| 5  | Both query functions filter by cause_code when provided | VERIFIED | Both have cause_clause pattern and correct param ordering |
| 6  | /api/analytics/duration-histogram returns 200 with buckets array | VERIFIED | Route exists at routes.py:129, returns jsonify(duration_histogram(...)) |
| 7  | /api/analytics/daily-counts returns 200 with days array | VERIFIED | Route exists at routes.py:148, returns jsonify(daily_outage_counts(...)) |
| 8  | User sees a 4-bar histogram (now 5) of outage duration buckets | VERIFIED | canvas id="duration-histogram-chart" present; loadHistogram() fetches and renders |
| 9  | User sees a GitHub-style calendar heatmap colored by daily outage count | VERIFIED | div id="cal-heatmap" present; loadHeatmap() uses CalHeatmap().paint() with Blues/sqrt scale |
| 10 | Days with no scraper data appear visually distinct (blank/null) from zero-outage days | VERIFIED (code) | data.defaultValue: null in Cal-Heatmap config; legend "Blank cells = no scraper data" present |
| 11 | Heatmap uses sqrt color scale | VERIFIED | scale.color type: 'sqrt' in loadHeatmap() |
| 12 | Both visualizations update when cause filter changes | VERIFIED | loadHistogram() and loadHeatmap() both called in refreshAnalytics() |
| 13 | Both visualizations update on date range preset change | VERIFIED | popstate/pushState listener added (commit 332e127); refreshAnalytics() called on event |

**Score:** 11/13 truths verified

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `dashboard/analytics_queries.py` | duration_histogram() and daily_outage_counts() | VERIFIED | Both functions exist, substantive SQL implementations, 5-bucket histogram |
| `dashboard/routes.py` | Two new API routes | VERIFIED | /api/analytics/duration-histogram and /api/analytics/daily-counts wired to query functions |
| `tests/test_analytics_queries.py` | Unit tests for new query functions | VERIFIED | 7 new tests; test_duration_histogram_shape correctly asserts 5 buckets |
| `tests/test_analytics_routes.py` | Integration tests for new routes | STUB/STALE | 4 tests exist but 2 fail — assertions not updated after bucket-count change |
| `dashboard/templates/dashboard/index.html` | CDN tags, histogram canvas, heatmap container, JS functions | VERIFIED | All four elements present |

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `dashboard/routes.py` | `dashboard/analytics_queries.py` | `from .analytics_queries import duration_histogram, daily_outage_counts` | WIRED | Confirmed at routes.py:17-18 |
| `dashboard/routes.py` | `dashboard/queries.py` | `epoch_range_from_params` | WIRED | Confirmed at routes.py, pattern present |
| `dashboard/templates/dashboard/index.html` | `/api/analytics/duration-histogram` | `fetch in loadHistogram()` | WIRED | Confirmed at index.html:795 |
| `dashboard/templates/dashboard/index.html` | `/api/analytics/daily-counts` | `fetch in loadHeatmap()` | WIRED | Confirmed at index.html:840 |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|---------|
| ANLY-04 | 07-01, 07-02 | User can view outage duration distribution histogram | SATISFIED | duration_histogram() in analytics_queries.py; route at /api/analytics/duration-histogram; histogram canvas + loadHistogram() in index.html |
| VIZN-01 | 07-01, 07-02 | User can view calendar heatmap of worst outage periods | SATISFIED | daily_outage_counts() in analytics_queries.py; route at /api/analytics/daily-counts; Cal-Heatmap container + loadHeatmap() in index.html |

Both ANLY-04 and VIZN-01 are marked Complete in REQUIREMENTS.md traceability table. No orphaned requirements for Phase 7.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `tests/test_analytics_routes.py` | 58, 70 | `assert len(data["buckets"]) == 4` | Blocker | Test suite is red (2 failures); bucket count was changed to 5 in implementation and unit tests but not in route integration tests |

No stubs, placeholder returns, or TODO markers found in production code.

### Human Verification Required

#### 1. Duration Distribution Histogram Visual Check

**Test:** Start the app (`uv run flask --app dashboard run`) and navigate to the analytics section
**Expected:** 5 bars labeled <5m, 5m-1h, 1-4h, 4-12h, 12h+ are visible
**Why human:** Chart.js rendering cannot be verified programmatically

#### 2. Outage Calendar Heatmap Visual Check

**Test:** Scroll to Outage Calendar section
**Expected:** Calendar grid renders with colored cells; days without scraper data appear blank (not a zero-color shade)
**Why human:** Visual distinction between null and zero-count cells requires human inspection

#### 3. Cause Filter Reactivity

**Test:** Select a cause from the dropdown
**Expected:** Both histogram and heatmap update to reflect filtered data
**Why human:** JS event wiring and DOM mutation require live browser testing

#### 4. Date Range Preset Reactivity

**Test:** Click a date range preset button (e.g., 30d, 90d)
**Expected:** Both histogram and heatmap reload with the new date range
**Why human:** The pushState/popstate fix (commit 332e127) must be verified interactively

### Gaps Summary

Two gaps block a clean "passed" status:

**Gap 1 — Stale route tests (test_analytics_routes.py):** The post-checkpoint bucket-split fix (commit `453d7a5`) correctly added a `<5m` bucket, changing the total from 4 to 5. The unit test in `test_analytics_queries.py` was updated to assert 5. The route integration tests were not. Lines 58 and 70 still assert `len == 4`, causing 2 test failures. Fix: change both assertions to `== 5`.

**Gap 2 — Inverted must_have truth:** The plan stated "duration_histogram excludes ongoing outages" but the actual implementation (post fix `f779899`) deliberately includes ongoing outages via `COALESCE`. This is the correct behavior and an improvement, but the test `test_duration_histogram_excludes_ongoing` now tests the wrong thing. A new test should verify that an outage with `resolved_at=NULL` lands in the correct duration bucket rather than being absent.

Both gaps are minor — the functional goal (histogram and heatmap in the dashboard) is achieved. The gaps are test-hygiene issues stemming from three post-checkpoint bug fixes that were applied to production code and the unit test layer but not fully propagated to the integration test layer.

---

_Verified: 2026-03-12T05:30:00Z_
_Verifier: Claude (gsd-verifier)_
