---
phase: 5
slug: core-charts
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-11
---

# Phase 5 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest (already installed) |
| **Config file** | `pyproject.toml` → `[tool.pytest.ini_options]` |
| **Quick run command** | `pytest tests/test_analytics_queries.py -x -q` |
| **Full suite command** | `pytest -x -q` |
| **Estimated runtime** | ~5 seconds |

---

## Sampling Rate

- **After every task commit:** Run `pytest tests/test_analytics_queries.py tests/test_dashboard.py -x -q`
- **After every plan wave:** Run `pytest -x -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 5 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 05-W0-01 | W0 | 0 | ANLY-01 | unit | `pytest tests/test_analytics_queries.py -x -k frequency` | ❌ W0 | ⬜ pending |
| 05-W0-02 | W0 | 0 | ANLY-02 | unit | `pytest tests/test_analytics_queries.py -x -k area` | ❌ W0 | ⬜ pending |
| 05-W0-03 | W0 | 0 | ANLY-06 | unit | `pytest tests/test_analytics_queries.py -x -k cause_breakdown` | ❌ W0 | ⬜ pending |
| 05-W0-04 | W0 | 0 | ANLY-05 | unit | `pytest tests/test_analytics_queries.py -x -k cause_code` | ❌ W0 | ⬜ pending |
| 05-W0-05 | W0 | 0 | ANLY-01,02,05,06 | integration | `pytest tests/test_dashboard.py -x -k analytics` | ❌ W0 | ⬜ pending |
| 05-01-01 | 01 | 1 | ANLY-01 | unit | `pytest tests/test_analytics_queries.py::test_outage_frequency_shape -x` | ✅ existing | ⬜ pending |
| 05-01-02 | 01 | 1 | ANLY-06 | unit | `pytest tests/test_analytics_queries.py::test_cause_breakdown_shape -x` | ✅ existing | ⬜ pending |
| 05-01-03 | 01 | 1 | ANLY-02 | unit | `pytest tests/test_analytics_queries.py::test_area_rankings_shape -x` | ✅ existing | ⬜ pending |
| 05-02-01 | 02 | 1 | ANLY-01,05,06 | integration | `pytest tests/test_dashboard.py -x -k analytics` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_analytics_queries.py` — range-boundary tests for `outage_frequency`, NULL-exclusion test for `area_rankings`, NULL-cause → "Unknown" test for `cause_breakdown`, cause-filter correctness tests
- [ ] `tests/test_dashboard.py` — route tests for 4 new analytics endpoints (`/api/analytics/frequency`, `/api/analytics/cause-breakdown`, `/api/analytics/area-rankings`, `/api/analytics/cause-options`)

*Existing shape tests pass with stubs and will continue passing after real SQL.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Chart renders visually correct bar chart | ANLY-01,02,06 | Canvas rendering not testable in pytest | Open dashboard, verify 3 charts display with correct axis labels |
| Cause dropdown updates all 3 charts | ANLY-05 | Browser interaction | Select a cause from dropdown, verify all charts update |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 5s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
