# Phase 2: Data Lifecycle - Research

**Researched:** 2026-03-11
**Domain:** APScheduler scheduling, SQLite schema migration, outage lifecycle tracking, ETR parsing
**Confidence:** HIGH

## Summary

Phase 2 extends the existing single-run scraper into a continuous 15-minute polling loop. The work has four independent tracks: (1) APScheduler-based scheduler wrapping `run_once()`, (2) schema migration adding lifecycle columns to outages and ETR columns to outage_snapshots, (3) resolution detection logic that marks outages resolved when absent from a poll, and (4) skip-fetch optimization using the already-cached `last_generation_path` state key.

All major decisions are locked in CONTEXT.md. The codebase is well-structured and the integration surface is small: `run_scheduler.py` imports `run_once()` and calls it on interval; storage changes are additive (ALTER TABLE); resolution detection is a post-tile-fetch step before metrics recording.

**Primary recommendation:** APScheduler 3.x BackgroundScheduler with IntervalTrigger; ALTER TABLE for schema migration; batch resolution detection via a single NOT IN query.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**Resolution Detection**
- Mark outage resolved when absent from a single poll (no grace period)
- resolved_at = last poll time where the outage appeared (last_seen), not the poll that noticed it missing
- Add last_seen_snapshot_id and resolved_at columns to the outages table (schema migration)
- If a resolved outage reappears with the same fingerprint, reopen it (clear resolved_at, update last_seen) — no duplicate records

**Scheduler Entrypoint**
- New file: run_scheduler.py (separate from run_scraper.py single-shot)
- run_scheduler.py imports run_once() and wraps with APScheduler BackgroundScheduler
- On non-bootstrap failure: retry once after ~60s, then wait for next cycle
- On bootstrap failure: log critical error but keep scheduler alive, retry next cycle (departure from Phase 1's strict halt — scheduler should be resilient)
- Graceful shutdown on SIGINT/SIGTERM — let current poll finish before exiting

**ETR Parsing**
- Parse ETR at write time, not on read
- Add etr_type (timestamp/expired/null/unknown) and etr_timestamp (epoch, nullable) columns to outage_snapshots
- Unknown ETR formats: store as etr_type='unknown', preserve raw string, log warning
- ETR history is already implicit via the outage_snapshots junction table — no extra table needed

**Skip-Fetch Optimization**
- Compare generation_path against last poll's cached value
- When unchanged: still run bootstrap + currentState + config (detect ID/config changes), but skip tile fetching
- No snapshot row created on skip, no resolution detection run
- Log skipped polls at INFO level + record metrics row with skip flag for observability
- Force a full fetch every hour (after 4 consecutive skips) as safety net against stale generation_path

### Claude's Discretion
- APScheduler configuration details (job store, executor type)
- Schema migration approach (ALTER TABLE vs recreate)
- Exact retry backoff timing for the single retry
- How to store the skip flag in scraper_metrics
- Resolution detection query strategy (batch vs per-outage)

### Deferred Ideas (OUT OF SCOPE)
None — discussion stayed within phase scope
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| SCRP-06 | System polls every 15 minutes, skipping when data generation path unchanged | APScheduler IntervalTrigger; skip-fetch logic uses `get_state(conn, "last_generation_path")`; consecutive_skips counter enforces hourly forced fetch |
| SCRP-07 | System tracks outage lifecycle (first_seen, last_seen, resolved) using composite fingerprint | ALTER TABLE adds last_seen_snapshot_id + resolved_at to outages; batch NOT IN resolution detection; reopen logic clears resolved_at |
| SCRP-08 | System parses ETR correctly: ISO timestamps, "ETR-EXP", and null | parse_etr() function at write time; ALTER TABLE adds etr_type + etr_timestamp to outage_snapshots; insert_outage_snapshot extended |
| SCRP-09 | System distinguishes planned (SO_ cause codes) from unplanned outages | Already implemented in upsert_outage (is_planned column + SO_ prefix check) — Phase 2 must verify this carries through with migration |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| APScheduler | 3.x | Background interval scheduler | Already decided; lightweight, no broker needed, BackgroundScheduler runs in same process |
| sqlite3 | stdlib | Database | Already in use throughout project |
| python-dotenv | 1.0+ | Environment config | Already in use |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pytest | 8.0+ | Test framework | All new tests |
| pytest-httpx | 0.35+ | HTTP mocking | Scheduler integration tests that exercise run_once() |

**APScheduler not yet in pyproject.toml — must be added:**
```bash
uv add apscheduler
```

APScheduler 3.x is the correct version to target. APScheduler 4.x is a breaking rewrite (async-first, different API) — do NOT use 4.x with this synchronous codebase.

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| APScheduler BackgroundScheduler | `sched` stdlib | sched requires manual loop management; APScheduler handles threading, missed jobs, graceful shutdown cleanly |
| ALTER TABLE migration | Schema recreate | ALTER TABLE is simpler for additive columns; recreate needed only for renames/drops |
| Batch NOT IN resolution query | Per-outage check | Batch is one query regardless of outage count; per-outage is N queries |

## Architecture Patterns

### File Layout
```
run_scheduler.py          # New — wraps run_once() with APScheduler
scraper/
├── etr_parser.py         # New — parse_etr(raw_etr) -> (etr_type, etr_timestamp)
├── storage.py            # Extended — update_outage_last_seen, mark_resolved, reopen_outage
├── state.py              # Unchanged
├── kubra_client.py       # Unchanged
db/
├── schema.sql            # Migration SQL added (ALTER TABLE stmts or migration function)
migrations/
└── 002_lifecycle.sql     # New — ALTER TABLE statements for Phase 2 columns
tests/
├── test_etr_parser.py    # New — unit tests for parse_etr()
├── test_lifecycle.py     # New — resolution detection, reopen logic
└── test_scheduler.py     # New — scheduler start/stop, retry behavior
```

### Pattern 1: APScheduler BackgroundScheduler
**What:** Runs `_poll_job()` on an IntervalTrigger in a daemon thread. Main thread blocks on a signal-aware loop.
**When to use:** Long-running background process with graceful shutdown requirement.

```python
# Source: APScheduler 3.x docs — https://apscheduler.readthedocs.io/en/3.x/
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

scheduler = BackgroundScheduler()
scheduler.add_job(
    _poll_job,
    trigger=IntervalTrigger(minutes=15),
    id="scraper_poll",
    max_instances=1,          # prevent overlap if a poll runs long
    coalesce=True,            # skip missed fires rather than backfill
)
scheduler.start()
```

**Key APScheduler 3.x settings for this use case:**
- `max_instances=1` — prevents overlapping polls if a cycle exceeds 15 minutes
- `coalesce=True` — if scheduler falls behind (e.g., long poll), fires once not N times
- `misfire_grace_time=60` — tolerate up to 60s late start before treating as missed

### Pattern 2: Graceful Shutdown via signal handling
```python
import signal, threading

shutdown_event = threading.Event()

def _handle_signal(signum, frame):
    logger.info("Shutdown signal received — waiting for current poll to finish")
    shutdown_event.set()

signal.signal(signal.SIGINT, _handle_signal)
signal.signal(signal.SIGTERM, _handle_signal)

scheduler.start()
shutdown_event.wait()   # block until signal
scheduler.shutdown(wait=True)  # waits for running job to complete
```

### Pattern 3: Retry-once wrapper
```python
import time

def _poll_job():
    try:
        run_once(db_path=DB_PATH, client=_client)
    except BootstrapError as exc:
        logger.critical("Bootstrap failed — will retry next cycle: %s", exc)
        # do NOT re-raise; scheduler stays alive
    except Exception as exc:
        logger.error("Poll failed: %s — retrying once in 60s", exc)
        time.sleep(RETRY_DELAY_S)
        try:
            run_once(db_path=DB_PATH, client=_client)
        except Exception as retry_exc:
            logger.error("Retry also failed: %s — waiting for next cycle", retry_exc)
```

### Pattern 4: Skip-fetch optimization inside run_once()
The skip logic slots into `run_once()` after Step 2 (currentState) and before Step 4 (create snapshot). The consecutive_skips counter lives in `scraper_state` so it survives restarts.

```python
# After fetching generation_path from currentState:
cached_path = get_state(conn, "last_generation_path")
consecutive_skips = int(get_state(conn, "consecutive_skips") or "0")
FORCE_FETCH_AFTER_N_SKIPS = 4

if generation_path == cached_path and consecutive_skips < FORCE_FETCH_AFTER_N_SKIPS:
    # Skip tile fetch
    set_state(conn, "consecutive_skips", str(consecutive_skips + 1))
    record_metrics(conn, poll_count=1, error_count=0, markers_fetched=0,
                   duration_ms=..., skipped=True)
    logger.info("Skip: generation_path unchanged (%s), skip #%d",
                generation_path, consecutive_skips + 1)
    return
else:
    set_state(conn, "consecutive_skips", "0")
    # continue with full fetch
```

### Pattern 5: Resolution detection (batch)
Run after tile fetch, before metrics recording. A single query finds all fingerprints that were active (no resolved_at) but did NOT appear in the current snapshot.

```python
def detect_resolutions(conn, snapshot_id: int, active_fingerprints: set[str], scraped_at: int):
    """Mark outages resolved if they didn't appear in the current snapshot."""
    if active_fingerprints:
        placeholders = ",".join("?" * len(active_fingerprints))
        conn.execute(
            f"""UPDATE outages
                SET resolved_at = last_seen_scraped_at,
                    last_seen_snapshot_id = (
                        SELECT id FROM snapshots
                        WHERE id = (SELECT MAX(snapshot_id)
                                    FROM outage_snapshots
                                    WHERE fingerprint = outages.fingerprint)
                    )
                WHERE resolved_at IS NULL
                AND fingerprint NOT IN ({placeholders})""",
            list(active_fingerprints),
        )
    else:
        # No active outages — resolve everything open
        conn.execute(
            """UPDATE outages SET resolved_at = ?
               WHERE resolved_at IS NULL""",
            (scraped_at,),
        )
    conn.commit()
```

A simpler and more maintainable approach: update `last_seen_snapshot_id` on every upsert (change `INSERT OR IGNORE` to `INSERT OR REPLACE` or use `ON CONFLICT`), then after the loop find unresolved outages missing from the current snapshot.

### Pattern 6: Reopen logic
```python
# When upsert_outage is called for a fingerprint with resolved_at set:
conn.execute(
    """UPDATE outages SET resolved_at = NULL, last_seen_snapshot_id = ?
       WHERE fingerprint = ? AND resolved_at IS NOT NULL""",
    (snapshot_id, fingerprint),
)
```

### Pattern 7: ETR parsing
```python
# scraper/etr_parser.py
import re
from datetime import datetime, timezone

_ISO_RE = re.compile(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}')

def parse_etr(raw: str | None) -> tuple[str, int | None]:
    """Return (etr_type, etr_timestamp_epoch).

    etr_type values: 'timestamp', 'expired', 'null', 'unknown'
    etr_timestamp: epoch seconds for 'timestamp' type, None otherwise
    """
    if raw is None:
        return ("null", None)
    if raw == "ETR-EXP":
        return ("expired", None)
    if _ISO_RE.match(raw):
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            return ("timestamp", int(dt.timestamp()))
        except ValueError:
            pass
    logger.warning("Unknown ETR format: %r", raw)
    return ("unknown", None)
```

### Anti-Patterns to Avoid
- **Using APScheduler 4.x:** The API is completely different (async-first). This project is sync. Use 3.x.
- **Raising inside the scheduler job for BootstrapError:** Phase 2 explicitly wants resilience — swallow BootstrapError, log critical, continue.
- **Re-creating schema.sql from scratch for migration:** Use ALTER TABLE for additive columns — preserves existing data.
- **Running resolution detection on skipped polls:** CONTEXT.md explicitly says no resolution detection on skip.
- **Per-outage resolution queries:** One batch NOT IN query is far more efficient.
- **Storing consecutive_skips in memory only:** Must survive restart — store in scraper_state.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Interval scheduling with missed-job handling | Custom threading.Timer loop | APScheduler BackgroundScheduler | Handles coalescing, max_instances, misfire grace, shutdown correctly |
| ETR ISO timestamp parsing | Manual string slicing | `datetime.fromisoformat()` (stdlib 3.11+) | Handles timezone offsets, sub-second precision |

## Common Pitfalls

### Pitfall 1: APScheduler 3.x vs 4.x API mismatch
**What goes wrong:** `from apscheduler.schedulers.background import BackgroundScheduler` works in 3.x but not 4.x.
**Why it happens:** APScheduler 4.x is a breaking rewrite.
**How to avoid:** Pin `apscheduler>=3.10,<4` in pyproject.toml.
**Warning signs:** ImportError on `apscheduler.schedulers.background`.

### Pitfall 2: Schema migration fails on existing DB
**What goes wrong:** `ALTER TABLE outages ADD COLUMN resolved_at` fails if the column already exists (e.g., running migrations twice).
**Why it happens:** SQLite ALTER TABLE does not support `IF NOT EXISTS`.
**How to avoid:** Wrap migration in a try/except for `OperationalError: duplicate column name`, or check `PRAGMA table_info(outages)` before altering.

### Pitfall 3: resolved_at semantics confusion
**What goes wrong:** Setting resolved_at to the current poll time instead of last_seen time.
**Why it happens:** Natural intuition is "mark resolved now."
**How to avoid:** resolved_at = scraped_at of the last snapshot where the outage appeared. The outage was last alive at the PREVIOUS poll, not the current one.

### Pitfall 4: Skipped polls treated as resolution events
**What goes wrong:** If a poll is skipped and resolution detection runs, all open outages get incorrectly resolved.
**Why it happens:** Resolution detection can't distinguish "no outages" from "skip."
**How to avoid:** Per CONTEXT.md — no resolution detection on skipped polls. Guard with early return.

### Pitfall 5: Foreign key violation on last_seen_snapshot_id
**What goes wrong:** ALTER TABLE adds `last_seen_snapshot_id` with a NOT NULL constraint, failing on existing rows that have NULL.
**How to avoid:** Add column as nullable first. Populate with `first_seen_snapshot_id` as default. Then optionally add NOT NULL constraint after backfill (or leave nullable).

### Pitfall 6: scraper_metrics missing skip flag column
**What goes wrong:** record_metrics() doesn't have a `skipped` parameter — need to extend it or use a separate approach.
**How to avoid:** Add `skipped INTEGER DEFAULT 0` column to scraper_metrics via ALTER TABLE. Extend `record_metrics()` signature with `skipped: bool = False`.

### Pitfall 7: run_once() modifies `last_generation_path` before skip check
**What goes wrong:** Current `run_once()` calls `set_state(conn, "last_generation_path", generation_path)` in Step 2, before the skip check. After skipping, the cached value is updated correctly — this is fine. But if the skip check happens BEFORE `set_state`, reads stale data. Order matters.
**How to avoid:** Read cached path first (`get_state`), then do skip check, then `set_state`. The current code order is: `set_state` at line 89, then skip check would go after. Move `get_state` call before line 89.

## Code Examples

### APScheduler BackgroundScheduler minimal setup
```python
# Source: https://apscheduler.readthedocs.io/en/3.x/userguide.html
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

scheduler = BackgroundScheduler(
    job_defaults={
        "coalesce": True,
        "max_instances": 1,
        "misfire_grace_time": 60,
    }
)
scheduler.add_job(poll_fn, IntervalTrigger(minutes=15))
scheduler.start()
# ... wait for shutdown signal ...
scheduler.shutdown(wait=True)
```

### SQLite ALTER TABLE migration (additive, safe)
```sql
-- migrations/002_lifecycle.sql
ALTER TABLE outages ADD COLUMN last_seen_snapshot_id INTEGER REFERENCES snapshots(id);
ALTER TABLE outages ADD COLUMN resolved_at INTEGER;  -- epoch seconds, NULL = active

ALTER TABLE outage_snapshots ADD COLUMN etr_type TEXT;       -- 'timestamp'|'expired'|'null'|'unknown'
ALTER TABLE outage_snapshots ADD COLUMN etr_timestamp INTEGER; -- epoch seconds, NULL unless etr_type='timestamp'

ALTER TABLE scraper_metrics ADD COLUMN skipped INTEGER DEFAULT 0;
```

### Resolution detection — batch UPDATE
```sql
-- Mark open outages that did NOT appear in snapshot :snapshot_id as resolved
UPDATE outages
SET resolved_at = (
    SELECT s.scraped_at FROM snapshots s
    WHERE s.id = outages.last_seen_snapshot_id
),
resolved_at_snapshot_id = last_seen_snapshot_id
WHERE resolved_at IS NULL
AND fingerprint NOT IN (
    SELECT fingerprint FROM outage_snapshots WHERE snapshot_id = :snapshot_id
);
```

### Upsert with last_seen update
```sql
-- upsert_outage needs to update last_seen_snapshot_id on re-appearance
INSERT INTO outages (fingerprint, first_seen_snapshot_id, start_time, cause, is_planned,
                     lat, lng, lat_rounded, lng_rounded, last_seen_snapshot_id)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(fingerprint) DO UPDATE SET
    last_seen_snapshot_id = excluded.last_seen_snapshot_id,
    resolved_at = NULL;  -- reopen if it was resolved
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `INSERT OR IGNORE` for upsert | `INSERT ... ON CONFLICT DO UPDATE` | SQLite 3.24+ (2018) | Allows last_seen update in one statement |
| `datetime.strptime` for ISO parsing | `datetime.fromisoformat()` | Python 3.7+, full TZ in 3.11 | Cleaner, handles `Z` suffix in 3.11+ |

**Deprecated/outdated:**
- APScheduler 4.x API: async-first redesign — do not use for synchronous code

## Open Questions

1. **`last_seen_scraped_at` vs `last_seen_snapshot_id` for resolved_at value**
   - What we know: resolved_at should be the scraped_at epoch of the last snapshot where outage appeared
   - What's unclear: Should resolved_at store epoch directly, or reference snapshot_id?
   - Recommendation: CONTEXT.md says `resolved_at` column — store epoch seconds directly. The snapshot_id is separately tracked as `last_seen_snapshot_id`. Join to `snapshots.scraped_at` to get the epoch for the UPDATE.

2. **Migration execution — where does it run?**
   - What we know: `init_db()` runs `schema.sql` via `executescript`.
   - What's unclear: Should migration SQL be appended to `schema.sql` (using `IF NOT EXISTS` where possible + try/except for ALTER TABLE) or run separately?
   - Recommendation: Add a `migrate_db(conn)` function in `storage.py` that runs ALTER TABLE statements wrapped in try/except for `OperationalError`. Call it from `init_db()` after the schema script.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 8.0+ |
| Config file | `pyproject.toml` — `[tool.pytest.ini_options]` |
| Quick run command | `uv run pytest tests/test_etr_parser.py tests/test_lifecycle.py -x -q` |
| Full suite command | `uv run pytest -x -q` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| SCRP-06 | Polls every 15 min; skips on unchanged path | unit | `uv run pytest tests/test_lifecycle.py::test_skip_fetch_unchanged_path -x` | ❌ Wave 0 |
| SCRP-06 | Forces full fetch after 4 consecutive skips | unit | `uv run pytest tests/test_lifecycle.py::test_force_fetch_after_4_skips -x` | ❌ Wave 0 |
| SCRP-06 | Metrics row recorded with skip flag on skip | unit | `uv run pytest tests/test_lifecycle.py::test_skip_records_metrics -x` | ❌ Wave 0 |
| SCRP-06 | Scheduler starts, runs job, shuts down cleanly | integration | `uv run pytest tests/test_scheduler.py::test_scheduler_lifecycle -x` | ❌ Wave 0 |
| SCRP-07 | Outage gets resolved_at when absent from poll | unit | `uv run pytest tests/test_lifecycle.py::test_resolution_detection -x` | ❌ Wave 0 |
| SCRP-07 | Resolved outage is reopened on reappearance | unit | `uv run pytest tests/test_lifecycle.py::test_reopen_resolved_outage -x` | ❌ Wave 0 |
| SCRP-07 | last_seen_snapshot_id updated each poll outage appears | unit | `uv run pytest tests/test_lifecycle.py::test_last_seen_updated -x` | ❌ Wave 0 |
| SCRP-08 | parse_etr ISO string returns ('timestamp', epoch) | unit | `uv run pytest tests/test_etr_parser.py::test_parse_etr_iso -x` | ❌ Wave 0 |
| SCRP-08 | parse_etr "ETR-EXP" returns ('expired', None) | unit | `uv run pytest tests/test_etr_parser.py::test_parse_etr_expired -x` | ❌ Wave 0 |
| SCRP-08 | parse_etr None returns ('null', None) | unit | `uv run pytest tests/test_etr_parser.py::test_parse_etr_null -x` | ❌ Wave 0 |
| SCRP-08 | parse_etr unknown string returns ('unknown', None) | unit | `uv run pytest tests/test_etr_parser.py::test_parse_etr_unknown -x` | ❌ Wave 0 |
| SCRP-09 | SO_ cause → is_planned=1 (already tested in test_storage.py) | unit | `uv run pytest tests/test_storage.py::test_upsert_outage_planned -x` | ✅ |

### Sampling Rate
- **Per task commit:** `uv run pytest tests/test_etr_parser.py tests/test_lifecycle.py -x -q`
- **Per wave merge:** `uv run pytest -x -q`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `tests/test_etr_parser.py` — covers SCRP-08 ETR parsing
- [ ] `tests/test_lifecycle.py` — covers SCRP-06 skip-fetch, SCRP-07 resolution/reopen
- [ ] `tests/test_scheduler.py` — covers SCRP-06 scheduler lifecycle
- [ ] APScheduler install: `uv add "apscheduler>=3.10,<4"`

## Sources

### Primary (HIGH confidence)
- Existing codebase (`run_scraper.py`, `scraper/storage.py`, `scraper/state.py`, `db/schema.sql`) — direct code inspection
- CONTEXT.md — locked user decisions
- Python stdlib docs — `datetime.fromisoformat`, `sqlite3` ON CONFLICT syntax

### Secondary (MEDIUM confidence)
- APScheduler 3.x docs — https://apscheduler.readthedocs.io/en/3.x/ — BackgroundScheduler, IntervalTrigger, shutdown(wait=True)
- SQLite docs — https://www.sqlite.org/lang_conflict.html — ON CONFLICT DO UPDATE (upsert)

### Tertiary (LOW confidence)
- None

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all libraries already in project or locked by CONTEXT.md decisions
- Architecture: HIGH — codebase fully read; integration points are clear and well-defined
- Pitfalls: HIGH — derived from direct code analysis (ordering issue in run_once, migration idempotency) not speculation

**Research date:** 2026-03-11
**Valid until:** 2026-06-11 (APScheduler 3.x is stable; SQLite upsert syntax unchanged since 3.24)
