---
phase: 3
slug: dashboard
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-11
---

# Phase 3 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x (already installed) |
| **Config file** | `pyproject.toml` — `[tool.pytest.ini_options]` `testpaths = ["tests"]` |
| **Quick run command** | `uv run pytest tests/test_dashboard.py -x -q` |
| **Full suite command** | `uv run pytest tests/ -q` |
| **Estimated runtime** | ~5 seconds |

---

## Sampling Rate

- **After every task commit:** Run `uv run pytest tests/test_dashboard.py -x -q`
- **After every plan wave:** Run `uv run pytest tests/ -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 5 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 03-01-01 | 01 | 1 | DASH-01 | integration | `uv run pytest tests/test_dashboard.py::test_timeline_returns_outages -x` | ❌ W0 | ⬜ pending |
| 03-01-02 | 01 | 1 | DASH-01 | integration | `uv run pytest tests/test_dashboard.py::test_timeline_pagination -x` | ❌ W0 | ⬜ pending |
| 03-01-03 | 01 | 1 | DASH-02 | integration | `uv run pytest tests/test_dashboard.py::test_timeline_filter_preset -x` | ❌ W0 | ⬜ pending |
| 03-01-04 | 01 | 1 | DASH-02 | integration | `uv run pytest tests/test_dashboard.py::test_timeline_filter_custom -x` | ❌ W0 | ⬜ pending |
| 03-01-05 | 01 | 1 | DASH-02 | integration | `uv run pytest tests/test_dashboard.py::test_filter_url_params -x` | ❌ W0 | ⬜ pending |
| 03-02-01 | 02 | 1 | DASH-03 | integration | `uv run pytest tests/test_dashboard.py::test_outage_detail -x` | ❌ W0 | ⬜ pending |
| 03-02-02 | 02 | 1 | DASH-03 | unit | `uv run pytest tests/test_dashboard.py::test_format_duration -x` | ❌ W0 | ⬜ pending |
| 03-03-01 | 03 | 1 | DASH-04 | integration | `uv run pytest tests/test_dashboard.py::test_freshness_endpoint -x` | ❌ W0 | ⬜ pending |
| 03-03-02 | 03 | 1 | DASH-04 | integration | `uv run pytest tests/test_dashboard.py::test_freshness_empty -x` | ❌ W0 | ⬜ pending |
| 03-04-01 | 04 | 2 | DASH-05 | integration | `uv run pytest tests/test_dashboard.py::test_timeline_is_planned_field -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_dashboard.py` — stubs for DASH-01 through DASH-05
- [ ] `dashboard/__init__.py` — app factory (needed before tests can import)
- [ ] `dashboard/routes.py` — blueprint stub (needed before test_client can find routes)
- [ ] `dashboard/queries.py` — SQL helpers including `format_duration`

*Framework already installed: `uv run pytest` works today.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Vertical timeline renders correctly | DASH-01 | Visual layout | Load /dashboard, verify chronological vertical timeline with outage nodes |
| Color coding planned vs unplanned | DASH-05 | CSS visual | Verify different colors for planned/unplanned nodes |
| Side panel slides out on click | DASH-03 | UI interaction | Click a timeline node, verify slide-out panel with details |
| Leaflet mini map renders in panel | DASH-03 | Map rendering | Open detail panel, verify map shows outage pin |
| Freshness badge color changes | DASH-04 | CSS visual | Verify green/yellow/red states based on staleness |
| Dark/light theme switching | N/A | OS preference | Toggle OS theme, verify dashboard follows |
| Pagination prev/next navigation | DASH-01 | UI interaction | Navigate pages, verify correct outage sets |
| Filter bar instant apply | DASH-02 | UI interaction | Click preset button, verify timeline updates without submit |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 5s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
