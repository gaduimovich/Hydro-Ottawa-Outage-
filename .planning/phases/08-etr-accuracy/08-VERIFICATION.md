---
phase: 08-etr-accuracy
verified: 2026-03-12T00:00:00Z
status: human_needed
score: 9/9 must-haves verified
human_verification:
  - test: "Scatter chart visual rendering"
    expected: "Scatter points with dashed diagonal reference line are visible on desktop"
    why_human: "Chart.js rendering cannot be verified programmatically from HTML source"
  - test: "Coverage subtitle display"
    expected: "Coverage subtitle shows 'Coverage: N of M outages (X%)' populated by JS"
    why_human: "JS execution and DOM update requires browser"
  - test: "Low-coverage fallback card"
    expected: "When coverage < 30%, chart container is hidden and encouraging message shown"
    why_human: "Conditional JS display logic requires live data and browser"
  - test: "Scatter tooltip detail"
    expected: "Hovering a scatter point shows cause, date, predicted/actual hours, error magnitude"
    why_human: "Chart.js tooltip callback requires browser interaction"
  - test: "Info icon tooltip"
    expected: "Hovering (?) icon shows 'Uses last recorded ETR before resolution'"
    why_human: "HTML title/tooltip requires browser hover"
  - test: "Filter integration"
    expected: "Changing cause dropdown or date range preset refreshes ETR accuracy chart"
    why_human: "JS event listener and chart reload require browser interaction"
  - test: "Responsive layout"
    expected: "Charts are side-by-side on desktop, stacked on mobile"
    why_human: "CSS grid responsive breakpoint requires browser resize"
---

# Phase 8: ETR Accuracy Verification Report

**Phase Goal:** ETR accuracy analysis — compare estimated vs actual restoration times
**Verified:** 2026-03-12
**Status:** human_needed (all automated checks passed; 7 visual/interactive items need browser confirmation)
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| #  | Truth | Status | Evidence |
|----|-------|--------|----------|
| 1  | `etr_accuracy()` returns points with `predicted_hours`, `actual_hours`, `error_hours` and `coverage` dict | VERIFIED | `def etr_accuracy` at analytics_queries.py:251; docstring and return shape confirmed |
| 2  | Coverage denominator excludes outages with no `etr_type` snapshots at all | VERIFIED | Denominator query uses `WHERE etr_type IS NOT NULL` to scope M; test `test_etr_accuracy_excludes_no_etr_outages_from_denominator` at line 486 |
| 3  | Cause filter narrows results to matching cause code only | VERIFIED | `test_etr_accuracy_cause_filter` at test_analytics_queries.py:507; `cause_clause` pattern in function body |
| 4  | `/api/analytics/etr-accuracy` returns 200 with correct JSON shape | VERIFIED | Route at routes.py:189; `test_api_etr_accuracy_200` at test_analytics_routes.py:101 |
| 5  | User sees scatter chart with predicted vs actual hours and dashed diagonal reference line | HUMAN NEEDED | `<canvas id="etr-accuracy-chart">` present; two Chart.js datasets in `loadEtrAccuracy()` including line type — rendering requires browser |
| 6  | Coverage rate subtitle shows N of M outages (X%) | HUMAN NEEDED | `coverageText.textContent = \`Coverage: \${coverage.n} of \${coverage.m}...\`` at index.html:890 — DOM update requires browser |
| 7  | Low-coverage state replaces chart with encouraging text when coverage < 30% | HUMAN NEEDED | `if (coverage.pct < 30)` guard at index.html:877; `etr-low-coverage` div present — conditional display requires browser |
| 8  | Chart responds to cause filter and date range filter | HUMAN NEEDED | `loadEtrAccuracy()` wired into `refreshAnalytics()` at index.html:1036; cause-select change listener at 1043 — interaction requires browser |
| 9  | Duration histogram and ETR accuracy are side-by-side on desktop | HUMAN NEEDED | `grid grid-cols-1 md:grid-cols-2 gap-6 mt-6` at index.html:221 — responsive CSS requires browser resize |

**Score:** 9/9 truths have supporting implementation (4 fully automated, 5 require human browser verification)

---

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `dashboard/analytics_queries.py` | `etr_accuracy()` with ETR selection rule | VERIFIED | `def etr_accuracy` at line 251; `ETR_ACCURACY_THRESHOLD = 0.30` at line 248; full correlated subquery implementation |
| `dashboard/routes.py` | `/api/analytics/etr-accuracy` endpoint | VERIFIED | Route at line 189; `etr_accuracy` imported at line 19; `epoch_range_from_params` used |
| `tests/test_analytics_queries.py` | `etr_accuracy` unit tests | VERIFIED | 5 test functions at lines 452–543 covering shape, coverage, denominator exclusion, cause filter, last-timestamp rule |
| `tests/test_analytics_routes.py` | `etr-accuracy` route integration test | VERIFIED | `test_api_etr_accuracy_200` at line 101 |
| `dashboard/templates/dashboard/index.html` | ETR accuracy scatter chart, 2-column layout, `loadEtrAccuracy()` | VERIFIED | All 4 required IDs present; `loadEtrAccuracy` function at line 839; 2-column grid at line 221 |

---

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `dashboard/routes.py` | `dashboard/analytics_queries.py` | `import etr_accuracy` | WIRED | `from .analytics_queries import (... etr_accuracy, ...)` at line 13/19 |
| `dashboard/routes.py` | `epoch_range_from_params` | date range parsing | WIRED | `epoch_range_from_params` imported at line 24; called in route handler |
| `dashboard/templates/dashboard/index.html` | `/api/analytics/etr-accuracy` | `fetch` in `loadEtrAccuracy()` | WIRED | `fetch('/api/analytics/etr-accuracy' + qs)` at line 853 |
| `loadEtrAccuracy()` | `refreshAnalytics()` | cause filter + date range events | WIRED | `loadEtrAccuracy()` called at line 1036 inside `refreshAnalytics()`; cause-select change and popstate both call `refreshAnalytics()` |

---

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| ANLY-03 | 08-01-PLAN, 08-02-PLAN | User can view ETR accuracy analytics (predicted vs actual resolution time) | SATISFIED | Backend query, API route, and frontend scatter chart all implemented; commits 6df70c6, 3a0cf32, d58d46a confirmed on main |

---

### Anti-Patterns Found

No blockers or stubs found. Scanned all 5 phase-modified files.

| File | Pattern | Severity | Notes |
|------|---------|----------|-------|
| None | — | — | All implementations are substantive |

---

### Human Verification Required

#### 1. Scatter Chart Visual Rendering

**Test:** Start app with `uv run python run_api.py`, visit http://127.0.0.1:5001/dashboard, scroll to analytics section.
**Expected:** ETR accuracy scatter chart renders with indigo scatter points and a dashed diagonal reference line ("perfect prediction" line).
**Why human:** Chart.js canvas rendering cannot be inspected from HTML source alone.

#### 2. Coverage Subtitle Display

**Test:** View the ETR accuracy card in browser.
**Expected:** Subtitle below title reads "Coverage: N of M outages (X%)" populated dynamically by JS.
**Why human:** DOM update from JS requires live browser execution.

#### 3. Low-Coverage Fallback Card

**Test:** If real data has coverage < 30%, verify the chart container is hidden and an encouraging message with N of M counts appears instead.
**Expected:** `etr-low-coverage` div visible; `etr-accuracy-container` hidden.
**Why human:** Conditional branch depends on live API response data.

#### 4. Scatter Point Tooltip

**Test:** Hover over a scatter point on the ETR accuracy chart.
**Expected:** Tooltip shows cause, date, predicted hours, actual hours, and error magnitude. Reference line has no tooltip.
**Why human:** Chart.js tooltip callback requires browser hover interaction.

#### 5. Info Icon Tooltip

**Test:** Hover over the `(?)` icon next to "ETR Accuracy" title.
**Expected:** Tooltip text reads "Uses last recorded ETR before resolution".
**Why human:** HTML tooltip requires browser hover.

#### 6. Filter Integration

**Test:** Select a specific cause from the cause dropdown. Then change the date range preset.
**Expected:** ETR accuracy chart refreshes with filtered data on each change.
**Why human:** JS event listeners and fetch calls require browser interaction.

#### 7. Responsive Layout

**Test:** Resize browser to mobile width (< 768px).
**Expected:** Duration histogram and ETR accuracy charts stack vertically instead of side-by-side.
**Why human:** CSS `md:grid-cols-2` responsive breakpoint requires browser resize.

---

## Summary

All backend code and frontend markup are fully implemented and substantive. The phase goal — ETR accuracy analysis comparing predicted vs actual restoration times — is implemented end-to-end:

- `etr_accuracy()` query with correct ETR selection rule (last timestamp before resolution), coverage calculation, and cause filtering
- `/api/analytics/etr-accuracy` route wired to the query
- Frontend scatter chart with diagonal reference line, coverage subtitle, low-coverage guard, and filter integration
- Full TDD test coverage (131 tests passing per SUMMARY)
- Commits verified on main branch

Requirement ANLY-03 is satisfied. Automated verification is complete. The 7 human verification items are visual/interactive behaviors that require a live browser — the code supporting all of them is present and correctly wired.

---

_Verified: 2026-03-12_
_Verifier: Claude (gsd-verifier)_
