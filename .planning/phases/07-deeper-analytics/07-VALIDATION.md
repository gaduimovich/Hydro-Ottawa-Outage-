---
phase: 7
slug: deeper-analytics
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-12
---

# Phase 7 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x |
| **Config file** | `pyproject.toml` — `[tool.pytest.ini_options]` |
| **Quick run command** | `uv run pytest tests/test_analytics_queries.py -x -q` |
| **Full suite command** | `uv run pytest -x -q` |
| **Estimated runtime** | ~5 seconds |

---

## Sampling Rate

- **After every task commit:** Run `uv run pytest tests/test_analytics_queries.py -x -q`
- **After every plan wave:** Run `uv run pytest -x -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 5 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 07-01-01 | 01 | 1 | ANLY-04 | unit | `uv run pytest tests/test_analytics_queries.py::test_duration_histogram_shape -x` | ❌ W0 | ⬜ pending |
| 07-01-02 | 01 | 1 | ANLY-04 | unit | `uv run pytest tests/test_analytics_queries.py::test_duration_histogram_ordering -x` | ❌ W0 | ⬜ pending |
| 07-01-03 | 01 | 1 | ANLY-04 | unit | `uv run pytest tests/test_analytics_queries.py::test_duration_histogram_excludes_ongoing -x` | ❌ W0 | ⬜ pending |
| 07-01-04 | 01 | 1 | ANLY-04 | unit | `uv run pytest tests/test_analytics_queries.py::test_duration_histogram_cause_filter -x` | ❌ W0 | ⬜ pending |
| 07-02-01 | 02 | 1 | VIZN-01 | unit | `uv run pytest tests/test_analytics_queries.py::test_daily_counts_excludes_gap_days -x` | ❌ W0 | ⬜ pending |
| 07-02-02 | 02 | 1 | VIZN-01 | unit | `uv run pytest tests/test_analytics_queries.py::test_daily_counts_zero_outage_day -x` | ❌ W0 | ⬜ pending |
| 07-03-01 | 03 | 2 | ANLY-04, VIZN-01 | integration | `uv run pytest tests/test_dashboard.py -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_analytics_queries.py` — extend with duration_histogram and daily_outage_counts tests
- [ ] `tests/test_dashboard.py` or new `tests/test_analytics_routes.py` — add route tests for new endpoints

*Existing test infrastructure covers framework setup.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Calendar heatmap renders with correct colors | VIZN-01 | Visual rendering | Open dashboard, verify heatmap colors distinguish zero vs no-data days |
| Heatmap log/sqrt scale prevents washout | VIZN-01 | Visual perception | Compare storm day vs normal day cell colors |
| Duration histogram bar chart renders | ANLY-04 | Visual rendering | Open dashboard, verify histogram shows 4 bucket bars |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 5s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
