---
phase: 4
slug: analytics-foundation
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-11
---

# Phase 4 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x |
| **Config file** | `pyproject.toml` → `[tool.pytest.ini_options]` |
| **Quick run command** | `pytest tests/test_analytics_queries.py -x` |
| **Full suite command** | `pytest tests/ -x` |
| **Estimated runtime** | ~5 seconds |

---

## Sampling Rate

- **After every task commit:** Run `pytest tests/test_dashboard.py tests/test_analytics_queries.py -x`
- **After every plan wave:** Run `pytest tests/ -x`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 5 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 04-01-01 | 01 | 0 | FILT-01 | unit | `pytest tests/test_dashboard.py::test_timeline_filter_preset_subday -x` | ❌ W0 | ⬜ pending |
| 04-01-02 | 01 | 0 | (success 3) | unit | `pytest tests/test_analytics_queries.py::test_indexes_exist -x` | ❌ W0 | ⬜ pending |
| 04-01-03 | 01 | 0 | (success 4) | unit | `pytest tests/test_analytics_queries.py -x` | ❌ W0 | ⬜ pending |
| 04-02-01 | 02 | 1 | FILT-01 | regression | `pytest tests/test_dashboard.py -x` | ✅ existing | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_analytics_queries.py` — stubs for shape contracts and index existence
- [ ] Sub-day preset test case in `tests/test_dashboard.py` — covers FILT-01 regression

*Existing `tests/conftest.py` and `db_conn` fixture cover analytics_queries tests — no new conftest needed.*

---

## Manual-Only Verifications

*All phase behaviors have automated verification.*

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 5s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
