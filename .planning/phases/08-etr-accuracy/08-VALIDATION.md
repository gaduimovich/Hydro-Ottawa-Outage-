---
phase: 8
slug: etr-accuracy
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-12
---

# Phase 8 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest (via `uv run pytest`) |
| **Config file** | `tests/` directory, `conftest.py` present |
| **Quick run command** | `uv run pytest tests/test_analytics_queries.py -k etr -x -q` |
| **Full suite command** | `uv run pytest -x -q` |
| **Estimated runtime** | ~5 seconds |

---

## Sampling Rate

- **After every task commit:** Run `uv run pytest tests/test_analytics_queries.py -k etr -x -q`
- **After every plan wave:** Run `uv run pytest -x -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 5 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 08-01-01 | 01 | 0 | ANLY-03 | unit | `uv run pytest tests/test_analytics_queries.py -k etr -x` | ❌ W0 | ⬜ pending |
| 08-01-02 | 01 | 1 | ANLY-03 | unit | `uv run pytest tests/test_analytics_queries.py -k etr -x` | ❌ W0 | ⬜ pending |
| 08-01-03 | 01 | 1 | ANLY-03 | integration | `uv run pytest tests/test_analytics_routes.py -k etr -x` | ❌ W0 | ⬜ pending |
| 08-01-04 | 01 | 2 | ANLY-03 | manual | N/A — visual chart verification | N/A | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_analytics_queries.py` — add `etr_accuracy` test cases (return shape, coverage calc, low-coverage, cause filter)
- [ ] `tests/test_analytics_routes.py` — add `/api/analytics/etr-accuracy` route test (200 + correct shape)

*Existing test infrastructure covers all other needs — only new test cases required.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Scatter chart renders with reference diagonal | ANLY-03 | Visual rendering in browser | Load analytics page, verify scatter + dashed diagonal line |
| Low-coverage card shows instead of chart when < 30% | ANLY-03 | Visual DOM swap | Reduce test data to trigger < 30% coverage, verify text card |
| Tooltip shows cause, date, predicted, actual, error | ANLY-03 | Hover interaction | Hover over scatter points, verify tooltip content |
| 2-column layout with histogram | ANLY-03 | Visual layout | Verify side-by-side on desktop, stacked on mobile |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 5s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
