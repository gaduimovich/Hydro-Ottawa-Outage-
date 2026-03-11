# Phase 4: Analytics Foundation - Research

**Researched:** 2026-03-11
**Domain:** SQLite index creation, Python module scaffolding, Flask filter extension, Tailwind UI
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- Stub only Phase 5 functions: `outage_frequency()`, `cause_breakdown()`, `area_rankings()`, `cause_filter_options()`
- Do NOT stub Phase 7-8 functions (duration distribution, heatmap, ETR accuracy)
- Stubs return hardcoded sample data matching expected response shapes (not NotImplementedError)
- Unit tests verify the shape contract of returned data
- Follow same pattern as existing `queries.py`: functions take `(db: Connection, from_epoch: int, to_epoch: int, ...)` and return dicts
- No class-based pattern — stay consistent with codebase
- `outage_frequency()` supports daily buckets only for now
- `cause_filter_options(db)` queries distinct cause codes dynamically from the DB — no hardcoded list
- Cause code labels deferred to Phase 5
- `cause_code` optional parameter added only to `outage_frequency()`, `cause_breakdown()`, `area_rankings()`
- `cause_filter_options()` does NOT take a cause_code param
- Stub uses raw lat/lng grid labels (e.g., "N45.4W75.7") for now

### Claude's Discretion

- Filter preset button placement and visual grouping (sub-day vs day+ presets)
- Default time range behavior (keep 7d default or change)
- Index creation strategy (migration script vs in-code CREATE INDEX IF NOT EXISTS)
- Sample data content in stubs (realistic shapes, exact values are flexible)

### Deferred Ideas (OUT OF SCOPE)

None — discussion stayed within phase scope
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| FILT-01 | User can filter timeline with granular presets (1hr, 6hr, 12hr, 1d, 3d) | `_PRESET_DAYS` extension pattern documented; HTML pill button pattern established in existing filter bar |
</phase_requirements>

---

## Summary

Phase 4 is entirely within the existing stack — no new packages, no new frameworks. It has three non-overlapping work streams: (1) extend `epoch_range_from_params()` and `_PRESET_DAYS` to accept sub-day presets expressed in seconds, (2) add three SQLite indexes via a new migration file using the established `migrate_db()` pattern, and (3) create `dashboard/analytics_queries.py` with four stub functions whose return shapes are locked by Phase 5 contracts.

All three streams are independent and can be tasked in parallel. The riskiest seam is the `epoch_range_from_params()` change because it is shared code touched by existing passing tests — any regression there breaks the existing test suite. The index migration is low-risk because `CREATE INDEX IF NOT EXISTS` is safe to re-run and the columns already exist in the schema.

**Primary recommendation:** Deliver the sub-day filter first (touches live code), then the migration (isolated DB change), then the stubs (pure new code). Test the filter change against the existing `test_dashboard.py` test for `range=invalid` to confirm error handling is preserved.

---

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| sqlite3 | stdlib | Index creation, analytics queries | Already the DB layer — no new package |
| Flask | >=3.1.3 | Routes / test client | Already in use |
| pytest | >=8.0 | Unit tests for stubs | Already configured in pyproject.toml |

### No New Dependencies
This phase adds zero new packages. All work is:
- Python stdlib (`sqlite3`, `time`, `datetime`)
- Existing Flask app factory pattern
- Existing `db_conn` / `seeded_client` pytest fixtures

---

## Architecture Patterns

### Recommended Project Structure (additions only)

```
dashboard/
├── queries.py              # EXTEND: _PRESET_DAYS + epoch_range_from_params()
├── analytics_queries.py    # NEW: stub module
└── templates/dashboard/
    └── index.html          # EXTEND: sub-day preset buttons

db/
└── migrations/
    └── 003_analytics_indexes.sql   # NEW: CREATE INDEX statements

tests/
└── test_analytics_queries.py       # NEW: shape contract tests
```

### Pattern 1: Extending `_PRESET_DAYS` for Sub-Day Presets

**What:** `_PRESET_DAYS` is a dict mapping preset strings to integer days. Sub-day presets use fractional days or a separate seconds-based dict. The cleaner approach given the code is a second dict `_PRESET_HOURS` or converting to a unified seconds-based `_PRESET_SECONDS` dict.

**Recommended approach:** Add `_PRESET_HOURS` alongside `_PRESET_DAYS` and update `epoch_range_from_params()` to check both. This avoids fractional arithmetic and keeps the existing `_PRESET_DAYS` untouched (backward-compatible).

```python
# dashboard/queries.py — additions

_PRESET_HOURS = {
    "1h":  1,
    "6h":  6,
    "12h": 12,
    "1d":  24,
}

def epoch_range_from_params(args) -> tuple[int, int]:
    range_param = args.get("range")
    ...
    if range_param is not None:
        if range_param in _PRESET_DAYS:
            days = _PRESET_DAYS[range_param]
            return now - days * 86400, now
        if range_param in _PRESET_HOURS:
            hours = _PRESET_HOURS[range_param]
            return now - hours * 3600, now
        raise ValueError(f"Unknown range preset: {range_param!r}")
```

**Note on FILT-01:** The requirement lists 1hr, 6hr, 12hr, 1d, 3d. CONTEXT.md's success criteria says 1hr, 6hr, 12hr, 1d (no 3d). The success criteria is the gating definition — implement 1h, 6h, 12h, 1d. Adding 3d is safe to include but not required for phase gate.

### Pattern 2: SQLite Index Migration

**What:** Create `db/migrations/003_analytics_indexes.sql` containing three `CREATE INDEX IF NOT EXISTS` statements. Call it from `migrate_db()` in `scraper/storage.py` using the same pattern as `002_lifecycle.sql`.

**Index targets** (derived from Phase 5 analytics query patterns):
- `outages(cause)` — cause breakdown, cause filter options
- `outages(resolved_at)` — frequency queries filtered to resolved outages
- `outage_snapshots(etr_timestamp)` — ETR accuracy queries (Phase 8, but index needed now)

```sql
-- db/migrations/003_analytics_indexes.sql
CREATE INDEX IF NOT EXISTS idx_outages_cause ON outages(cause);
CREATE INDEX IF NOT EXISTS idx_outages_resolved_at ON outages(resolved_at);
CREATE INDEX IF NOT EXISTS idx_outage_snapshots_etr_timestamp ON outage_snapshots(etr_timestamp);
```

**Migration wiring in `scraper/storage.py`:** Add a `migrate_003()` call inside `migrate_db()` or extend `migrate_db()` to apply all migration files in order. The simplest approach is adding a second migration call after the existing one:

```python
def migrate_db(conn: sqlite3.Connection) -> None:
    _apply_migration(conn, "002_lifecycle.sql")
    _apply_migration(conn, "003_analytics_indexes.sql")
```

Where `_apply_migration` is a refactored version of the current logic. Alternatively, inline the second migration directly — same pattern, less refactoring.

### Pattern 3: `analytics_queries.py` Stub Module

**What:** New module in `dashboard/` with four functions. Each returns a hardcoded dict matching the expected Phase 5 response shape. Functions accept `(db: Connection, from_epoch: int, to_epoch: int, ...)` matching `queries.py` conventions.

```python
# dashboard/analytics_queries.py
import sqlite3


def outage_frequency(
    db: sqlite3.Connection,
    from_epoch: int,
    to_epoch: int,
    cause_code: str | None = None,
) -> dict:
    """Return daily outage counts over the requested period.

    Stub: returns hardcoded sample data matching Phase 5 contract.

    Returns:
        {"buckets": [{"date": "YYYY-MM-DD", "count": int}, ...]}
    """
    return {
        "buckets": [
            {"date": "2026-03-01", "count": 3},
            {"date": "2026-03-02", "count": 1},
            {"date": "2026-03-03", "count": 5},
        ]
    }


def cause_breakdown(
    db: sqlite3.Connection,
    from_epoch: int,
    to_epoch: int,
    cause_code: str | None = None,
) -> dict:
    """Return outage counts grouped by cause code.

    Stub: returns hardcoded sample data matching Phase 5 contract.

    Returns:
        {"breakdown": [{"cause": str | None, "count": int}, ...]}
    """
    return {
        "breakdown": [
            {"cause": "OH_TREE", "count": 12},
            {"cause": "STORMWIND", "count": 7},
            {"cause": None, "count": 2},
        ]
    }


def area_rankings(
    db: sqlite3.Connection,
    from_epoch: int,
    to_epoch: int,
    cause_code: str | None = None,
) -> dict:
    """Return grid areas ranked by outage frequency.

    Stub: returns hardcoded sample data using raw lat/lng grid labels.

    Returns:
        {"rankings": [{"area": str, "count": int}, ...]}
    """
    return {
        "rankings": [
            {"area": "N45.4W75.7", "count": 8},
            {"area": "N45.3W75.6", "count": 5},
            {"area": "N45.5W75.8", "count": 3},
        ]
    }


def cause_filter_options(db: sqlite3.Connection) -> dict:
    """Return distinct cause codes present in the database.

    This is the only non-stub in this module — it performs a real DB query
    so Phase 5 can use it immediately without replacement.

    Returns:
        {"causes": [str | None, ...]}
    """
    rows = db.execute(
        "SELECT DISTINCT cause FROM outages ORDER BY cause"
    ).fetchall()
    return {"causes": [row[0] for row in rows]}
```

**Note:** `cause_filter_options` is proposed as a real query (not a stub) because it is trivially simple and has no shape ambiguity. The CONTEXT.md says stubs return hardcoded data — if the user wants strict stub behavior, it should also return hardcoded data. The planner should decide; this is within Claude's discretion for "sample data content."

### Pattern 4: Sub-Day Filter Buttons in HTML

**What:** Add 1h/6h/12h/1d buttons before the existing 7d button, with a visual separator between sub-day and day+ groups. Uses identical Tailwind pill button classes as existing buttons.

**Recommended grouping:** Two `<div class="flex gap-1">` blocks inside the existing flex container, separated by a pipe `<span>` — same pattern already used between presets and the custom date range.

```html
<!-- Sub-day group -->
<div class="flex gap-1">
  <button data-range="1h"  onclick="setFilter('1h')"
          class="preset-btn px-3 py-1.5 text-sm rounded-full border border-slate-300 dark:border-slate-600
                 hover:bg-blue-50 dark:hover:bg-blue-900/30 transition-colors">1h</button>
  <button data-range="6h"  onclick="setFilter('6h')" ...>6h</button>
  <button data-range="12h" onclick="setFilter('12h')" ...>12h</button>
  <button data-range="1d"  onclick="setFilter('1d')" ...>1d</button>
</div>

<!-- Divider -->
<span class="text-slate-300 dark:text-slate-600 hidden sm:inline">|</span>

<!-- Day+ group (existing) -->
<div class="flex gap-1">
  <button data-range="7d" ...>7d</button>
  ...
</div>
```

`highlightActivePreset()` already works by matching `btn.dataset.range === activeRange` — no changes needed there, new buttons automatically participate.

### Anti-Patterns to Avoid

- **Changing `_PRESET_DAYS` dict keys:** Existing tests call `range=7d`, `range=30d`, etc. The dict must remain unchanged.
- **Using `NotImplementedError` in stubs:** CONTEXT.md explicitly requires hardcoded sample data, not exceptions.
- **Running `CREATE INDEX` inside `schema.sql`:** New indexes go in migration `003` — schema.sql is for initial table structure and its existing indexes.
- **Class-based analytics module:** The codebase uses module-level functions only.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Sub-day time math | Custom time parsing | `int(time.time()) - hours * 3600` | stdlib `time` is already used throughout |
| Index existence check | Check before create | `CREATE INDEX IF NOT EXISTS` | SQLite built-in |
| DB migration orchestration | Custom versioning | Extend existing `migrate_db()` | Already established pattern |
| Test DB setup | Custom fixture | Existing `db_conn` fixture from `conftest.py` | Already handles `init_db()` |

---

## Common Pitfalls

### Pitfall 1: `3d` in FILT-01 vs Success Criteria Mismatch
**What goes wrong:** REQUIREMENTS.md FILT-01 lists "1hr, 6hr, 12hr, 1d, 3d" but CONTEXT.md success criteria lists only "1hr, 6hr, 12hr, 1d". Implementing 3d is technically in-scope by requirements but not gated by success criteria.
**How to avoid:** Implement 1h, 6h, 12h, 1d as the minimum. Adding 3d is a free extension but should not block the phase gate.

### Pitfall 2: Migration Not Applied to Test DB
**What goes wrong:** `test_analytics_queries.py` uses `db_conn` fixture which calls `init_db()` → `migrate_db()`. If `003_analytics_indexes.sql` is not included in `migrate_db()`, the indexes won't exist in test DBs, and `EXPLAIN QUERY PLAN` verification tests will fail.
**How to avoid:** Wire the new migration into `migrate_db()` before writing any tests.

### Pitfall 3: `cause_filter_options` Signature Mismatch
**What goes wrong:** This function takes only `db` (no epoch params). If you accidentally add `from_epoch`/`to_epoch` to match the other three functions, callers in Phase 5 will break.
**How to avoid:** Keep signature as `cause_filter_options(db: sqlite3.Connection) -> dict` — verified by CONTEXT.md locked decision.

### Pitfall 4: `epoch_range_from_params` Error Path Breaks on Unknown Sub-Day
**What goes wrong:** Current code raises `ValueError(f"Unknown range preset: {range_param!r}")` if `range_param not in _PRESET_DAYS`. After adding `_PRESET_HOURS`, the check order matters — the new preset keys must be checked before raising the error.
**How to avoid:** Check both dicts before falling through to `raise ValueError`.
**Warning sign:** `test_timeline_invalid_range` test (which hits `range=invalid`) will still pass; but a test for `range=1h` returning 200 must be added and run.

### Pitfall 5: `etr_timestamp` Index on `outage_snapshots` Not `outages`
**What goes wrong:** `etr_timestamp` is on the `outage_snapshots` table (added by migration 002), not on `outages`. Creating the index on the wrong table causes a SQLite error.
**How to avoid:** `CREATE INDEX IF NOT EXISTS idx_outage_snapshots_etr_timestamp ON outage_snapshots(etr_timestamp)` — confirm table with `db/schema.sql` + `002_lifecycle.sql`.

---

## Code Examples

### Verifying Index Use with EXPLAIN QUERY PLAN

```python
# In a test or ad-hoc script — verifies success criterion 3
result = db.execute(
    "EXPLAIN QUERY PLAN SELECT cause, COUNT(*) FROM outages "
    "WHERE resolved_at IS NOT NULL GROUP BY cause"
).fetchall()
plan_text = " ".join(str(row) for row in result)
assert "USING INDEX" in plan_text or "idx_outages" in plan_text
```

### Checking Migration Idempotency
`CREATE INDEX IF NOT EXISTS` is safe to call on an already-indexed DB — no error raised. Verify:

```python
# Second call to migrate_db on same DB must not raise
migrate_db(conn)  # first call (already applied)
migrate_db(conn)  # second call — must succeed silently
```

### Unit Test Pattern for Shape Contracts

```python
# tests/test_analytics_queries.py
import sqlite3
from scraper.storage import init_db
from dashboard.analytics_queries import (
    outage_frequency, cause_breakdown, area_rankings, cause_filter_options
)
import pytest


@pytest.fixture()
def db(tmp_path):
    path = str(tmp_path / "analytics_test.db")
    conn = init_db(path)
    yield conn
    conn.close()


def test_outage_frequency_shape(db):
    result = outage_frequency(db, 0, 9999999999)
    assert "buckets" in result
    assert isinstance(result["buckets"], list)
    for bucket in result["buckets"]:
        assert "date" in bucket
        assert "count" in bucket
        assert isinstance(bucket["count"], int)


def test_cause_breakdown_shape(db):
    result = cause_breakdown(db, 0, 9999999999)
    assert "breakdown" in result
    for item in result["breakdown"]:
        assert "cause" in item
        assert "count" in item


def test_area_rankings_shape(db):
    result = area_rankings(db, 0, 9999999999)
    assert "rankings" in result
    for item in result["rankings"]:
        assert "area" in item
        assert "count" in item


def test_cause_filter_options_shape(db):
    result = cause_filter_options(db)
    assert "causes" in result
    assert isinstance(result["causes"], list)


def test_cause_filter_options_empty_db(db):
    """Empty DB returns empty causes list — not an error."""
    result = cause_filter_options(db)
    assert result["causes"] == []
```

---

## State of the Art

| Old Approach | Current Approach | Notes |
|--------------|------------------|-------|
| `_PRESET_DAYS` only | `_PRESET_DAYS` + `_PRESET_HOURS` | Extension; old keys unchanged |
| No analytics indexes | `idx_outages_cause`, `idx_outages_resolved_at`, `idx_outage_snapshots_etr_timestamp` | Phase 4 adds them |
| No analytics module | `dashboard/analytics_queries.py` with stubs | Phase 5 replaces stubs with real SQL |

---

## Open Questions

1. **`cause_filter_options` — stub or real query?**
   - What we know: CONTEXT.md says "stubs return hardcoded sample data". The function is also trivially implementable as a real `SELECT DISTINCT` with no risk.
   - What's unclear: Whether the planner should make it a real query or stub.
   - Recommendation: Implement as a real `SELECT DISTINCT` query. It's simpler than maintaining hardcoded data and Phase 5 can use it immediately. If this violates user intent, it's a one-line change to stub it.

2. **`3d` preset — include or omit?**
   - REQUIREMENTS.md FILT-01 lists it; success criteria does not.
   - Recommendation: Include it — adding one more key to `_PRESET_HOURS` is trivial and satisfies the letter of FILT-01.

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 8.x |
| Config file | `pyproject.toml` → `[tool.pytest.ini_options]` testpaths = ["tests"] |
| Quick run command | `pytest tests/test_analytics_queries.py -x` |
| Full suite command | `pytest tests/ -x` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| FILT-01 | `range=1h` returns 200 and correct epoch window | unit | `pytest tests/test_dashboard.py::test_timeline_filter_preset_subday -x` | Wave 0 |
| FILT-01 | Existing presets (7d, 30d, 90d, 1y) still return 200 | regression | `pytest tests/test_dashboard.py -x` | Yes (existing) |
| (success 3) | SQLite indexes exist and are used by EXPLAIN QUERY PLAN | unit | `pytest tests/test_analytics_queries.py::test_indexes_exist -x` | Wave 0 |
| (success 4) | `analytics_queries.py` stubs return correct shapes | unit | `pytest tests/test_analytics_queries.py -x` | Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest tests/test_dashboard.py tests/test_analytics_queries.py -x`
- **Per wave merge:** `pytest tests/ -x`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `tests/test_analytics_queries.py` — covers shape contracts and index existence
- [ ] Sub-day preset test case in `tests/test_dashboard.py` — covers FILT-01 regression

*(Existing `tests/conftest.py` and `db_conn` fixture cover analytics_queries tests — no new conftest needed)*

---

## Sources

### Primary (HIGH confidence)
- Direct read of `dashboard/queries.py` — `_PRESET_DAYS`, `epoch_range_from_params()`, function signatures
- Direct read of `db/schema.sql` — table names and column names for index targets
- Direct read of `db/migrations/002_lifecycle.sql` — confirms `etr_timestamp` is on `outage_snapshots`
- Direct read of `scraper/storage.py` — `migrate_db()` pattern
- Direct read of `dashboard/templates/dashboard/index.html` — pill button pattern, `highlightActivePreset()`
- Direct read of `tests/test_dashboard.py` + `tests/conftest.py` — existing test patterns and fixtures
- Direct read of `pyproject.toml` — pytest config, no new packages available

### Secondary (MEDIUM confidence)
- SQLite documentation: `CREATE INDEX IF NOT EXISTS` and `EXPLAIN QUERY PLAN` behavior — well-established SQLite features, no external verification needed given stable stdlib

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — entire phase uses existing packages and patterns
- Architecture: HIGH — all patterns derived directly from reading existing codebase
- Pitfalls: HIGH — pitfalls derived from reading the actual code, not assumptions

**Research date:** 2026-03-11
**Valid until:** 2026-06-11 (stable domain — SQLite stdlib and Flask patterns)
