# Phase 6: Data Export - Research

**Researched:** 2026-03-11
**Domain:** Flask streaming responses, CSV/JSON export, filter-aware query patterns
**Confidence:** HIGH

## Summary

Phase 6 adds two export endpoints (`/api/export/csv` and `/api/export/export/json`) that stream
the filtered outage dataset to the browser as a downloadable file. The non-negotiable constraint
from the project decision log is that exports use Flask's `stream_with_context` with a generator
— never `fetchall()` — so server memory stays flat even for multi-year date ranges.

The filter parameters are identical to those already used by `/api/timeline` and the analytics
routes: `range` / `from` / `to` (epoch range) and `cause` (optional cause code). The frontend
reads these from its existing `URLSearchParams` state and constructs the export URL at click time.
No new filter logic or state management is needed.

The stack is pure stdlib: Python's `csv` module for CSV and `json` for JSON (both already in the
standard library), Flask's `stream_with_context` + `Response` for streaming, and `SQLite`'s
cursor iteration for zero-copy row streaming. No new Python packages are required.

**Primary recommendation:** Two new Blueprint routes in `dashboard/routes.py` using
`stream_with_context` generator functions, plus two export buttons in the existing dashboard
template that construct the URL from current filter state.

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| EXPT-01 | User can export filtered outage data to CSV | Flask `stream_with_context` + Python `csv` module + `Content-Disposition: attachment` header |
| EXPT-02 | User can export filtered outage data to JSON | Flask `stream_with_context` + manual JSON chunk generation + `Content-Disposition: attachment` header |
</phase_requirements>

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| Flask `stream_with_context` | Flask 3.1.3 (already installed) | Keeps app context alive across generator yields | Required for streaming in Flask — without it, `g` and `current_app` are torn down mid-stream |
| Python `csv` | stdlib | CSV serialization with correct quoting/escaping | Handles edge cases (commas in cause strings, None values) that hand-rolled code misses |
| Python `json` | stdlib | JSON serialization | Used for per-row JSON chunks in streaming array output |
| `sqlite3` cursor iteration | stdlib | Yields rows one at a time without loading all into memory | SQLite cursors are lazy iterators — `execute()` returns a cursor, no `fetchall()` needed |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `io.StringIO` | stdlib | In-memory string buffer for `csv.writer` | Required because `csv.writer` needs a file-like object; use per-row, not for the whole file |
| Flask `Response` | Flask 3.1.3 | Wraps the generator with correct headers | Used when headers must be set before the generator starts |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `stream_with_context` generator | `fetchall()` + `jsonify()` | Works for small datasets but causes OOM on large ranges — explicitly rejected in project decisions |
| `io.StringIO` per row for CSV | `csv.writer` to a `io.StringIO` for whole file | Whole-file approach loads everything into memory — defeats the purpose |
| Manual JSON array construction | `json.dumps(rows)` | `json.dumps` on a list requires all rows in memory — rejected |

**Installation:** No new packages needed — all stdlib + Flask already in `pyproject.toml`.

---

## Architecture Patterns

### Recommended Project Structure

No new files required beyond adding routes to `dashboard/routes.py` and buttons to
`dashboard/templates/dashboard/index.html`. Tests go in `tests/test_export.py`.

```
dashboard/
├── routes.py          # ADD: /api/export/csv and /api/export/json routes
├── queries.py         # REUSE: epoch_range_from_params, get_db
└── templates/
    └── dashboard/
        └── index.html # ADD: Export CSV / Export JSON buttons
tests/
└── test_export.py     # NEW: integration tests for both export endpoints
```

### Pattern 1: Streaming CSV with `stream_with_context`

**What:** A generator function yields CSV rows one at a time, wrapped in `stream_with_context`
so Flask's app context (and therefore `g.db`) stays valid for the full duration of the stream.

**When to use:** Any export where the result set is potentially unbounded (full date-range query).

**Example:**

```python
# Source: Flask docs — https://flask.palletsprojects.com/en/3.1.x/patterns/streaming/
import csv
import io
from flask import Response, stream_with_context, request
from .queries import epoch_range_from_params, get_db

@dashboard_bp.route("/api/export/csv")
def api_export_csv():
    try:
        from_epoch, to_epoch = epoch_range_from_params(request.args)
    except ValueError as exc:
        return {"error": str(exc)}, 400

    cause = request.args.get("cause") or None

    def generate():
        db = get_db()
        cause_clause = "AND o.cause = ?" if cause else ""
        sql = """
            SELECT
                o.fingerprint, o.start_time, o.cause, o.is_planned,
                o.lat, o.lng, o.resolved_at,
                s_first.scraped_at AS first_seen_at,
                os_latest.cust_affected, os_latest.crew_status,
                os_latest.etr, os_latest.etr_type
            FROM outages o
            JOIN snapshots s_first ON s_first.id = o.first_seen_snapshot_id
            JOIN outage_snapshots os_latest
                 ON  os_latest.fingerprint = o.fingerprint
                 AND os_latest.snapshot_id = (
                       SELECT MAX(snapshot_id) FROM outage_snapshots
                       WHERE fingerprint = o.fingerprint
                 )
            WHERE s_first.scraped_at BETWEEN ? AND ?
              {cause_clause}
            ORDER BY s_first.scraped_at DESC
        """.format(cause_clause=cause_clause)
        params = (from_epoch, to_epoch, cause) if cause else (from_epoch, to_epoch)

        cursor = db.execute(sql, params)
        columns = [d[0] for d in cursor.description]

        # Yield header row
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(columns)
        yield buf.getvalue()

        # Yield data rows one at a time (cursor is a lazy iterator)
        for row in cursor:
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(list(row))
            yield buf.getvalue()

    return Response(
        stream_with_context(generate()),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=outages.csv"},
    )
```

### Pattern 2: Streaming JSON Array

**What:** Manually construct a JSON array by yielding `[`, then row objects separated by commas,
then `]`. This avoids accumulating any list in memory.

**When to use:** JSON export of an unbounded result set.

**Example:**

```python
import json
from flask import Response, stream_with_context, request

@dashboard_bp.route("/api/export/json")
def api_export_json():
    try:
        from_epoch, to_epoch = epoch_range_from_params(request.args)
    except ValueError as exc:
        return {"error": str(exc)}, 400

    cause = request.args.get("cause") or None

    def generate():
        db = get_db()
        cause_clause = "AND o.cause = ?" if cause else ""
        sql = """...""".format(cause_clause=cause_clause)  # same SQL as CSV
        params = (from_epoch, to_epoch, cause) if cause else (from_epoch, to_epoch)

        cursor = db.execute(sql, params)
        columns = [d[0] for d in cursor.description]

        yield "[\n"
        first = True
        for row in cursor:
            obj = dict(zip(columns, row))
            prefix = "" if first else ",\n"
            first = False
            yield prefix + json.dumps(obj)
        yield "\n]"

    return Response(
        stream_with_context(generate()),
        mimetype="application/json",
        headers={"Content-Disposition": "attachment; filename=outages.json"},
    )
```

### Pattern 3: Frontend Export Button — Build URL from Current Filter State

**What:** Export buttons read the current `URLSearchParams` from `window.location.search` (or
the same `params` object the timeline uses) and append `cause` if selected.

**When to use:** Both Export CSV and Export JSON buttons.

**Example (vanilla JS, inline in template):**

```javascript
function exportData(format) {
  const params = new URLSearchParams(window.location.search);
  const causeVal = document.getElementById('cause-select').value;
  const exportParams = new URLSearchParams();
  if (params.has('range')) exportParams.set('range', params.get('range'));
  if (params.has('from'))  exportParams.set('from',  params.get('from'));
  if (params.has('to'))    exportParams.set('to',    params.get('to'));
  if (causeVal)            exportParams.set('cause', causeVal);
  window.location.href = `/api/export/${format}?` + exportParams.toString();
}
```

Calling `window.location.href` triggers a browser download for endpoints that return
`Content-Disposition: attachment` — no `fetch()` or blob handling required.

### Anti-Patterns to Avoid

- **`fetchall()` in the generator:** Pulls the entire result set into memory before yielding
  anything — defeats streaming entirely.
- **`return jsonify(list(cursor))` pattern from other routes:** The analytics routes use this
  because they are capped at 500 rows. Export routes have no cap and must not follow that pattern.
- **Missing `stream_with_context`:** If the generator is passed to `Response()` without wrapping,
  Flask tears down the app context at the end of the request function, causing `RuntimeError:
  Working outside of application context` when the generator resumes. This is the most common
  streaming bug in Flask.
- **Reusing `io.StringIO` across rows:** Accumulates all CSV content in memory. Create a new
  `StringIO` per row (or use `getvalue()` + truncate).
- **`Content-Disposition` without `attachment`:** Without `attachment`, browser renders the
  content inline instead of triggering a Save dialog.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| CSV quoting and escaping | Custom string formatting with commas | `csv.writer` | Cause strings can contain commas; `None` must become empty string; quoting rules are non-trivial |
| JSON number serialization | `str(row)` | `json.dumps(dict(zip(columns, row)))` | Handles `None` → `null`, integers stay integers |
| Filter param parsing | Duplicate `epoch_range_from_params` logic | Reuse `epoch_range_from_params` from `queries.py` | Already tested, already handles all presets and custom ranges |

**Key insight:** The only novel code in this phase is the streaming wrapper. All filter logic and
SQL patterns are direct reuse of existing Phase 4/5 patterns.

---

## Common Pitfalls

### Pitfall 1: Forgetting `stream_with_context`

**What goes wrong:** `RuntimeError: Working outside of application context` raised mid-stream,
after the request function has already returned 200. The HTTP response starts successfully, then
the connection drops or returns an incomplete file.

**Why it happens:** Flask's app context and request context are pushed for the duration of the
view function. When the view function returns a plain generator (not wrapped), the contexts are
popped immediately. When the generator resumes to yield the next row, `get_db()` calls
`current_app.config` which is no longer available.

**How to avoid:** Always wrap: `Response(stream_with_context(generate()), ...)`. The `get_db()`
call must be INSIDE the generator (after `stream_with_context` wraps it), not before.

**Warning signs:** Works in tests (which run synchronously) but fails in production with real
WSGI servers like Gunicorn.

### Pitfall 2: `get_db()` Called Outside the Generator

**What goes wrong:** `db = get_db()` is called in the view function body (before `return
Response(...)`), then `db` is captured by the generator closure. The generator runs after the
request context is torn down, and the connection in `g` is closed by `close_db()` before the
generator finishes.

**Why it happens:** `close_db` is registered as `teardown_appcontext` — it runs when the app
context is popped.

**How to avoid:** Call `get_db()` as the FIRST statement inside the generator function body,
not outside it.

### Pitfall 3: Empty Cause Param Creates Wrong SQL

**What goes wrong:** `request.args.get('cause')` returns `""` (empty string) when the user
selects "All causes". Using `cause_clause = "AND o.cause = ?" if cause else ""` with `cause = ""`
evaluates as falsy in Python — this is correct behavior — but only if the normalization
`cause = request.args.get('cause') or None` is applied first.

**How to avoid:** Mirror the established pattern from analytics routes:
`cause = request.args.get('cause') or None`

**Warning signs:** Filtering by empty cause returns zero results instead of all results.

### Pitfall 4: `cursor.description` is None Before Execute

**What goes wrong:** Accessing `cursor.description` before `db.execute()` returns `None` — it is
only populated after a query runs.

**How to avoid:** Always get `cursor = db.execute(sql, params)` first, then
`columns = [d[0] for d in cursor.description]`.

### Pitfall 5: Binary vs Text Mode for CSV

**What goes wrong:** `csv.writer` on Python 3 requires a text-mode file object. Using `io.BytesIO`
instead of `io.StringIO` raises `TypeError: a bytes-like object is required`.

**How to avoid:** Always use `io.StringIO()` for the CSV buffer; Flask's `Response` encodes the
yielded strings to bytes when `mimetype="text/csv"`.

---

## Code Examples

Verified patterns from existing codebase and Flask documentation:

### Existing Cause Param Normalization (from Phase 5, confirmed in routes.py)

```python
# Source: dashboard/routes.py (Phase 5)
cause = request.args.get("cause") or None
```

### Existing SQL Pattern for Cause Filtering (from analytics_queries.py)

```python
# Source: dashboard/analytics_queries.py
cause_clause = "AND o.cause = ?" if cause_code else ""
sql = """
    SELECT ...
    WHERE s.scraped_at BETWEEN ? AND ?
      {cause_clause}
    ...
""".format(cause_clause=cause_clause)
params = (from_epoch, to_epoch, cause_code) if cause_code else (from_epoch, to_epoch)
```

### Cursor Column Names (sqlite3 cursor.description)

```python
# sqlite3 cursor.description returns list of 7-tuples; index 0 is the column name
cursor = db.execute(sql, params)
columns = [d[0] for d in cursor.description]
# cursor is now a lazy row iterator — for row in cursor: yields sqlite3.Row objects
```

### Flask Response with Content-Disposition Header

```python
# Source: Flask docs (stream_with_context pattern)
from flask import Response, stream_with_context

return Response(
    stream_with_context(generate()),
    mimetype="text/csv",
    headers={"Content-Disposition": "attachment; filename=outages.csv"},
)
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `fetchall()` + `jsonify()` | `stream_with_context` generator | Flask 0.9+ (long established) | Memory stays flat on large exports |
| Blob download via `fetch()` + `URL.createObjectURL()` | `window.location.href` redirect | N/A — both valid | `location.href` is simpler; no JS blob lifecycle management needed for file downloads |

**Deprecated/outdated:**
- `send_file` with `BytesIO`: Works but requires all content in memory before sending. Appropriate
  for small static files, not for database-backed streaming exports.

---

## Open Questions

1. **SQL columns to include in export**
   - What we know: The detail view (`_DETAIL_SQL`) includes `lat_rounded`, `lng_rounded` which the
     timeline does not expose. Export could include more columns than the UI shows.
   - What's unclear: Whether `lat_rounded`/`lng_rounded` should be in the export, and whether
     `etr_timestamp` (epoch integer) is useful raw or should be formatted.
   - Recommendation: Export all columns from the timeline SQL plus `lat_rounded`/`lng_rounded`.
     Leave `etr_timestamp` as raw epoch (it's an integer and consistent). Planner can decide.

2. **Filename includes filter context**
   - What we know: `outages.csv` is a workable default filename.
   - What's unclear: Whether the filename should encode the range (e.g., `outages-7d.csv`).
   - Recommendation: Keep it simple — `outages.csv` / `outages.json`. The filter is implicit in
     the file contents. Planner can override if desired.

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 8.x |
| Config file | `pyproject.toml` — `[tool.pytest.ini_options]` `testpaths = ["tests"]` |
| Quick run command | `uv run pytest tests/test_export.py -x` |
| Full suite command | `uv run pytest` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| EXPT-01 | GET /api/export/csv returns 200 with text/csv content-type | integration | `uv run pytest tests/test_export.py::test_export_csv_200 -x` | ❌ Wave 0 |
| EXPT-01 | CSV Content-Disposition header triggers download | integration | `uv run pytest tests/test_export.py::test_export_csv_content_disposition -x` | ❌ Wave 0 |
| EXPT-01 | CSV header row matches expected columns | integration | `uv run pytest tests/test_export.py::test_export_csv_columns -x` | ❌ Wave 0 |
| EXPT-01 | CSV respects cause filter — only matching rows returned | integration | `uv run pytest tests/test_export.py::test_export_csv_cause_filter -x` | ❌ Wave 0 |
| EXPT-01 | CSV respects date range — out-of-range rows excluded | integration | `uv run pytest tests/test_export.py::test_export_csv_date_filter -x` | ❌ Wave 0 |
| EXPT-02 | GET /api/export/json returns 200 with application/json content-type | integration | `uv run pytest tests/test_export.py::test_export_json_200 -x` | ❌ Wave 0 |
| EXPT-02 | JSON output is a valid JSON array | integration | `uv run pytest tests/test_export.py::test_export_json_valid_array -x` | ❌ Wave 0 |
| EXPT-02 | JSON Content-Disposition header triggers download | integration | `uv run pytest tests/test_export.py::test_export_json_content_disposition -x` | ❌ Wave 0 |
| EXPT-02 | JSON respects cause filter | integration | `uv run pytest tests/test_export.py::test_export_json_cause_filter -x` | ❌ Wave 0 |
| EXPT-01 + EXPT-02 | Empty result set (no matching outages) returns valid empty export | integration | `uv run pytest tests/test_export.py::test_export_empty_result -x` | ❌ Wave 0 |
| EXPT-01 + EXPT-02 | Invalid range param returns 400 | integration | `uv run pytest tests/test_export.py::test_export_invalid_range -x` | ❌ Wave 0 |

**Note on streaming in Flask test client:** `response.data` collects the full streamed response
body — streaming generators are fully consumed by the test client, making streaming-specific
assertions possible with standard `response.data.decode()`.

### Sampling Rate

- **Per task commit:** `uv run pytest tests/test_export.py -x`
- **Per wave merge:** `uv run pytest`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps

- [ ] `tests/test_export.py` — all export endpoint tests (EXPT-01, EXPT-02); no fixtures needed
  beyond re-using the `seed_outage` helper and `seeded_client` pattern from `test_dashboard.py`

*(Existing test infrastructure covers all other phase requirements — only new file needed is
`tests/test_export.py`.)*

---

## Sources

### Primary (HIGH confidence)

- Flask 3.1.3 codebase / docs — `stream_with_context`, `Response`, `Content-Disposition`
  patterns verified by reading existing Flask usage in `dashboard/routes.py`
- `dashboard/routes.py` (read directly) — established patterns for cause param normalization,
  `epoch_range_from_params`, `get_db` usage confirmed
- `dashboard/analytics_queries.py` (read directly) — SQL `cause_clause` / `str.format()` pattern
  confirmed
- `pyproject.toml` (read directly) — Flask 3.1.3, no new packages needed

### Secondary (MEDIUM confidence)

- Python stdlib `csv` module — standard CSV writer pattern (well-established, no version concerns)
- Python stdlib `json` module — `json.dumps` per-object pattern for streaming JSON arrays

### Tertiary (LOW confidence)

- None — all claims in this document are backed by direct codebase inspection or well-established
  Python/Flask stdlib patterns.

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all tools are stdlib or already-installed Flask; no new dependencies
- Architecture: HIGH — `stream_with_context` is the canonical Flask streaming pattern; SQL reuses
  established Phase 4/5 patterns confirmed in the codebase
- Pitfalls: HIGH — `stream_with_context` context lifecycle pitfall is documented in Flask docs and
  confirmed by reading the existing `close_db` teardown registration in `dashboard/__init__.py`

**Research date:** 2026-03-11
**Valid until:** 2026-09-11 (Flask 3.x streaming API is stable; stdlib csv/json are permanent)
