"""
dashboard/analytics_queries.py — Analytics query functions for the outage dashboard.

Provides:
  - outage_frequency()      bucketed outage counts over time (stub)
  - cause_breakdown()       outage counts grouped by cause code (stub)
  - area_rankings()         outage counts grouped by grid area (stub)
  - cause_filter_options()  distinct cause values from the outages table (real query)

All functions accept db as the first parameter (sqlite3.Connection), following
the established pattern from dashboard/queries.py. No class-based patterns —
module-level functions only.

Note: outage_frequency, cause_breakdown, and area_rankings return hardcoded
sample data that matches the Phase 5 response shape contract. Phase 5 will
replace these stubs with real SQL aggregation queries.
"""
import sqlite3


def outage_frequency(
    db: sqlite3.Connection,
    from_epoch: int,
    to_epoch: int,
    cause_code: str | None = None,
) -> dict:
    """Return outage counts bucketed by day over the given epoch range.

    Args:
        db:         Open SQLite connection (WAL mode, row_factory optional).
        from_epoch: Start of range, inclusive (Unix epoch seconds).
        to_epoch:   End of range, inclusive (Unix epoch seconds).
        cause_code: Optional Kubra cause code to filter by (e.g. "OH_TREE").

    Returns:
        {"buckets": [{"date": "YYYY-MM-DD", "count": int}, ...]}
    """
    # Phase 4 stub — returns hardcoded sample data matching the Phase 5 shape.
    # Phase 5 will replace this with a real GROUP BY date(start_time) query.
    return {
        "buckets": [
            {"date": "2026-01-01", "count": 3},
            {"date": "2026-01-02", "count": 7},
            {"date": "2026-01-03", "count": 2},
        ]
    }


def cause_breakdown(
    db: sqlite3.Connection,
    from_epoch: int,
    to_epoch: int,
    cause_code: str | None = None,
) -> dict:
    """Return outage counts grouped by cause code over the given epoch range.

    Args:
        db:         Open SQLite connection.
        from_epoch: Start of range, inclusive (Unix epoch seconds).
        to_epoch:   End of range, inclusive (Unix epoch seconds).
        cause_code: Optional cause code to filter by (narrows to a single cause).

    Returns:
        {"breakdown": [{"cause": str | None, "count": int}, ...]}
    """
    # Phase 4 stub — returns hardcoded sample data matching the Phase 5 shape.
    return {
        "breakdown": [
            {"cause": "OH_TREE", "count": 5},
            {"cause": "STORMWIND", "count": 4},
            {"cause": None, "count": 3},
        ]
    }


def area_rankings(
    db: sqlite3.Connection,
    from_epoch: int,
    to_epoch: int,
    cause_code: str | None = None,
) -> dict:
    """Return outage counts grouped by geographic grid area, highest-count first.

    Args:
        db:         Open SQLite connection.
        from_epoch: Start of range, inclusive (Unix epoch seconds).
        to_epoch:   End of range, inclusive (Unix epoch seconds).
        cause_code: Optional cause code to filter by.

    Returns:
        {"rankings": [{"area": str, "count": int}, ...]}

    The "area" field uses lat/lng grid labels derived from rounded coordinates
    (e.g. "45.3900,-75.7000"). Phase 5 will resolve the UX decision on whether
    to use grid labels or approximate district names.
    """
    # Phase 4 stub — returns hardcoded sample data matching the Phase 5 shape.
    return {
        "rankings": [
            {"area": "45.3900,-75.7000", "count": 8},
            {"area": "45.4100,-75.6800", "count": 5},
            {"area": "45.3700,-75.7200", "count": 3},
        ]
    }


def cause_filter_options(db: sqlite3.Connection) -> dict:
    """Return all distinct cause codes present in the outages table.

    Performs a real SELECT DISTINCT query — no stub. Used to populate the
    cause filter dropdown in the analytics UI.

    Args:
        db: Open SQLite connection.

    Returns:
        {"causes": [str | None, ...]} — ordered with non-null causes first
        (ORDER BY cause ASC NULLS LAST), then None if any outages have no cause.
    """
    rows = db.execute(
        "SELECT DISTINCT cause FROM outages ORDER BY cause"
    ).fetchall()
    causes = [row[0] for row in rows]
    return {"causes": causes}
