---
phase: 1
slug: scraper-foundation
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-11
---

# Phase 1 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x |
| **Config file** | `pyproject.toml` `[tool.pytest.ini_options]` — Wave 0 installs |
| **Quick run command** | `uv run pytest tests/ -x -q` |
| **Full suite command** | `uv run pytest tests/ -v` |
| **Estimated runtime** | ~5 seconds |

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
| — | 01 | 0 | SCRP-01 | unit | `uv run pytest tests/test_kubra_client.py::test_bootstrap_parse -x` | ❌ W0 | ⬜ pending |
| — | 01 | 0 | SCRP-02 | unit | `uv run pytest tests/test_kubra_client.py::test_current_state_parse -x` | ❌ W0 | ⬜ pending |
| — | 01 | 0 | SCRP-03 | unit | `uv run pytest tests/test_kubra_client.py::test_config_parse -x` | ❌ W0 | ⬜ pending |
| — | 01 | 0 | SCRP-04 | unit | `uv run pytest tests/test_kubra_client.py::test_tile_url_qkh -x` | ❌ W0 | ⬜ pending |
| — | 01 | 0 | SCRP-04 | unit | `uv run pytest tests/test_kubra_client.py::test_tile_404_returns_empty -x` | ❌ W0 | ⬜ pending |
| — | 01 | 0 | SCRP-05 | unit | `uv run pytest tests/test_storage.py::test_state_persistence -x` | ❌ W0 | ⬜ pending |
| — | 01 | 0 | SCRP-05 | integration | `uv run pytest tests/test_storage.py::test_state_survives_restart -x` | ❌ W0 | ⬜ pending |
| — | 01 | 0 | SCRP-10 | unit | `uv run pytest tests/test_kubra_client.py::test_ssl_client_scoping -x` | ❌ W0 | ⬜ pending |
| — | 01 | 0 | SCRP-11 | unit | `uv run pytest tests/test_storage.py::test_raw_verbatim_storage -x` | ❌ W0 | ⬜ pending |
| — | 01 | 0 | SCRP-11 | unit | `uv run pytest tests/test_storage.py::test_etr_variants -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/__init__.py` — empty package marker
- [ ] `tests/test_kubra_client.py` — covers SCRP-01 through SCRP-04, SCRP-10
- [ ] `tests/test_storage.py` — covers SCRP-05, SCRP-11
- [ ] `tests/conftest.py` — shared fixtures (in-memory SQLite, sample tile JSON, mock HTML)
- [ ] Framework install: `uv add --dev pytest pytest-httpx` — if pyproject.toml does not exist yet

*If none: "Existing infrastructure covers all phase requirements."*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Live endpoint produces actual outage rows | SCRP-01–04 | Requires real Kubra API call (user must approve) | Run `python -m hydro_ottawa.scraper --once` and verify SQLite has rows |
| SSL suppression on hydroottawa.com | SCRP-10 | Requires real HTTPS connection | Run bootstrap against live endpoint, confirm no SSL error |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 5s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
