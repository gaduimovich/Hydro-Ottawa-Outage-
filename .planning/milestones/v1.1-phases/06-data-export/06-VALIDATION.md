---
phase: 6
slug: data-export
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-11
---

# Phase 6 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x |
| **Config file** | `pyproject.toml` — `[tool.pytest.ini_options]` |
| **Quick run command** | `uv run pytest tests/test_export.py -x` |
| **Full suite command** | `uv run pytest` |
| **Estimated runtime** | ~5 seconds |

---

## Sampling Rate

- **After every task commit:** Run `uv run pytest tests/test_export.py -x`
- **After every plan wave:** Run `uv run pytest`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 5 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 06-01-01 | 01 | 1 | EXPT-01, EXPT-02 | integration | `uv run pytest tests/test_export.py -x` | ❌ W0 | ⬜ pending |
| 06-01-02 | 01 | 1 | EXPT-01 | integration | `uv run pytest tests/test_export.py::test_export_csv_200 -x` | ❌ W0 | ⬜ pending |
| 06-01-03 | 01 | 1 | EXPT-02 | integration | `uv run pytest tests/test_export.py::test_export_json_200 -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_export.py` — stubs for EXPT-01, EXPT-02 export endpoint tests
- Reuses existing `seed_outage` helper and `seeded_client` pattern from `test_dashboard.py`

*Existing infrastructure covers all other phase requirements.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Export buttons visible in dashboard UI | EXPT-01, EXPT-02 | Visual UI verification | Click Export CSV and Export JSON buttons, verify file downloads |
| Browser triggers save dialog on export | EXPT-01, EXPT-02 | Browser behavior | Click export, verify download dialog appears |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 5s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
