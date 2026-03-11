---
phase: 02
slug: data-lifecycle
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-11
---

# Phase 02 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.x |
| **Config file** | pyproject.toml |
| **Quick run command** | `uv run pytest tests/ -x -q` |
| **Full suite command** | `uv run pytest tests/ -v` |
| **Estimated runtime** | ~2 seconds |

---

## Sampling Rate

- **After every task commit:** Run `uv run pytest tests/ -x -q`
- **After every plan wave:** Run `uv run pytest tests/ -v`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 5 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 02-01-01 | 01 | 1 | SCRP-06 | unit+integration | `uv run pytest tests/test_scheduler.py -v` | ❌ W0 | ⬜ pending |
| 02-01-02 | 01 | 1 | SCRP-07 | unit | `uv run pytest tests/test_lifecycle.py -v` | ❌ W0 | ⬜ pending |
| 02-02-01 | 02 | 1 | SCRP-08 | unit | `uv run pytest tests/test_etr.py -v` | ❌ W0 | ⬜ pending |
| 02-02-02 | 02 | 1 | SCRP-09 | unit | `uv run pytest tests/test_planned.py -v` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_scheduler.py` — stubs for SCRP-06 (polling, skip-fetch, forced fetch)
- [ ] `tests/test_lifecycle.py` — stubs for SCRP-07 (resolution detection, reopen)
- [ ] `tests/test_etr.py` — stubs for SCRP-08 (ETR parsing: ISO, ETR-EXP, null, unknown)
- [ ] `tests/test_planned.py` — stubs for SCRP-09 (SO_ cause code detection)

*Existing conftest.py and test infrastructure from Phase 1 covers shared fixtures.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Graceful shutdown on SIGTERM | SCRP-06 | Requires signal delivery to running process | Start scheduler, send SIGTERM, verify clean exit |
| Live Kubra generation_path skip | SCRP-06 | Requires real API to verify skip logic | Run scheduler, wait for 2 polls, check logs for skip message |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 5s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
