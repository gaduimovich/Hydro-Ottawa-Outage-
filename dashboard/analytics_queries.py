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

from dashboard import neighbourhoods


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
    cause_clause = "AND o.cause = ?" if cause_code else ""
    sql = """
        SELECT date(s.scraped_at, 'unixepoch') AS day, COUNT(*) AS cnt
        FROM outages o
        JOIN snapshots s ON s.id = o.first_seen_snapshot_id
        WHERE s.scraped_at BETWEEN ? AND ?
          {cause_clause}
        GROUP BY day ORDER BY day LIMIT 500
    """.format(cause_clause=cause_clause)
    params = (from_epoch, to_epoch, cause_code) if cause_code else (from_epoch, to_epoch)
    rows = db.execute(sql, params).fetchall()
    return {"buckets": [{"date": row[0], "count": row[1]} for row in rows]}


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
    cause_clause = "AND o.cause = ?" if cause_code else ""
    sql = """
        SELECT COALESCE(o.cause, 'Unknown') AS cause, COUNT(*) AS cnt
        FROM outages o
        JOIN snapshots s ON s.id = o.first_seen_snapshot_id
        WHERE s.scraped_at BETWEEN ? AND ?
          {cause_clause}
        GROUP BY o.cause ORDER BY cnt DESC LIMIT 500
    """.format(cause_clause=cause_clause)
    params = (from_epoch, to_epoch, cause_code) if cause_code else (from_epoch, to_epoch)
    rows = db.execute(sql, params).fetchall()
    return {"breakdown": [{"cause": row[0], "count": row[1]} for row in rows]}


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
    cause_clause = "AND o.cause = ?" if cause_code else ""
    sql = """
        SELECT
            ROUND(o.lat_rounded, 1) AS lat1,
            ROUND(o.lng_rounded, 1) AS lng1,
            COUNT(*) AS cnt
        FROM outages o
        JOIN snapshots s ON s.id = o.first_seen_snapshot_id
        WHERE s.scraped_at BETWEEN ? AND ?
          AND o.lat_rounded IS NOT NULL
          {cause_clause}
        GROUP BY ROUND(o.lat_rounded, 1), ROUND(o.lng_rounded, 1)
        ORDER BY cnt DESC LIMIT 500
    """.format(cause_clause=cause_clause)
    params = (from_epoch, to_epoch, cause_code) if cause_code else (from_epoch, to_epoch)
    rows = db.execute(sql, params).fetchall()

    # Aggregate rows that resolve to the same neighbourhood name
    totals: dict[str, int] = {}
    for lat1, lng1, cnt in rows:
        name = neighbourhoods.lookup(lat1, lng1)
        totals[name] = totals.get(name, 0) + cnt

    ranked = sorted(totals.items(), key=lambda x: x[1], reverse=True)
    return {"rankings": [{"area": area, "count": count} for area, count in ranked]}


def heatmap_data(
    db: sqlite3.Connection,
    from_epoch: int,
    to_epoch: int,
    cause_code: str | None = None,
) -> dict:
    """Return raw coordinate points for the geographic heatmap.

    Args:
        db:         Open SQLite connection.
        from_epoch: Start of range, inclusive (Unix epoch seconds).
        to_epoch:   End of range, inclusive (Unix epoch seconds).
        cause_code: Optional cause code to filter by.

    Returns:
        {"points": [{"lat": float, "lng": float, "count": int}, ...]}
    """
    cause_clause = "AND o.cause = ?" if cause_code else ""
    sql = """
        SELECT ROUND(o.lat_rounded, 1) AS lat, ROUND(o.lng_rounded, 1) AS lng, COUNT(*) AS cnt
        FROM outages o
        JOIN snapshots s ON s.id = o.first_seen_snapshot_id
        WHERE s.scraped_at BETWEEN ? AND ?
          AND o.lat_rounded IS NOT NULL
          {cause_clause}
        GROUP BY lat, lng
        ORDER BY cnt DESC LIMIT 500
    """.format(cause_clause=cause_clause)
    params = (from_epoch, to_epoch, cause_code) if cause_code else (from_epoch, to_epoch)
    rows = db.execute(sql, params).fetchall()
    return {"points": [{"lat": row[0], "lng": row[1], "count": row[2]} for row in rows]}


def duration_histogram(
    db: sqlite3.Connection,
    from_epoch: int,
    to_epoch: int,
    cause_code: str | None = None,
) -> dict:
    """Return count of outages bucketed by duration.

    Ongoing outages use current time for duration calculation.

    Args:
        db:         Open SQLite connection.
        from_epoch: Start of range, inclusive (Unix epoch seconds).
        to_epoch:   End of range, inclusive (Unix epoch seconds).
        cause_code: Optional cause code to filter by.

    Returns:
        {"buckets": [{"label": "<5m", "count": int}, ...]}
        Buckets always returned in order: <5m, 5m-1h, 1-4h, 4-12h, 12h+
    """
    cause_clause = "AND o.cause = ?" if cause_code else ""
    sql = """
        SELECT
            CASE
                WHEN (COALESCE(o.resolved_at, strftime('%s','now')) - s.scraped_at) < 300   THEN '<5m'
                WHEN (COALESCE(o.resolved_at, strftime('%s','now')) - s.scraped_at) < 3600  THEN '5m-1h'
                WHEN (COALESCE(o.resolved_at, strftime('%s','now')) - s.scraped_at) < 14400 THEN '1-4h'
                WHEN (COALESCE(o.resolved_at, strftime('%s','now')) - s.scraped_at) < 43200 THEN '4-12h'
                ELSE '12h+'
            END AS bucket,
            COUNT(*) AS cnt
        FROM outages o
        JOIN snapshots s ON s.id = o.first_seen_snapshot_id
        WHERE s.scraped_at BETWEEN ? AND ?
          {cause_clause}
        GROUP BY bucket
    """.format(cause_clause=cause_clause)
    params = (from_epoch, to_epoch, cause_code) if cause_code else (from_epoch, to_epoch)
    rows = {row[0]: row[1] for row in db.execute(sql, params).fetchall()}
    ordered = ["<5m", "5m-1h", "1-4h", "4-12h", "12h+"]
    return {"buckets": [{"label": b, "count": rows.get(b, 0)} for b in ordered]}


def daily_outage_counts(
    db: sqlite3.Connection,
    from_epoch: int,
    to_epoch: int,
    cause_code: str | None = None,
) -> dict:
    """Return per-day outage counts for days that had scraper activity.

    Days absent from the result had no scraper activity (downtime gaps).
    Days present with count=0 had scraper activity but zero new outages.

    Args:
        db:         Open SQLite connection.
        from_epoch: Start of range, inclusive (Unix epoch seconds).
        to_epoch:   End of range, inclusive (Unix epoch seconds).
        cause_code: Optional cause code to filter by (in JOIN ON, not WHERE,
                    so zero-outage days still appear with count=0).

    Returns:
        {"days": [{"date": "YYYY-MM-DD", "count": int}, ...]}
    """
    cause_clause = "AND o.cause = ?" if cause_code else ""
    sql = """
        SELECT
            date(s.scraped_at, 'unixepoch') AS day,
            COUNT(o.fingerprint) AS cnt
        FROM snapshots s
        LEFT JOIN outages o
               ON o.first_seen_snapshot_id = s.id
               {cause_clause}
        WHERE s.scraped_at BETWEEN ? AND ?
        GROUP BY day
        ORDER BY day
    """.format(cause_clause=cause_clause)
    params = (cause_code, from_epoch, to_epoch) if cause_code else (from_epoch, to_epoch)
    rows = db.execute(sql, params).fetchall()
    return {"days": [{"date": row[0], "count": row[1]} for row in rows]}


ETR_ACCURACY_THRESHOLD = 0.30  # 30% minimum coverage to display chart


def etr_accuracy(
    db: sqlite3.Connection,
    from_epoch: int,
    to_epoch: int,
    cause_code: str | None = None,
) -> dict:
    """Return ETR accuracy data points and coverage rate for resolved outages.

    ETR Selection Rule: Uses the last etr_type='timestamp' snapshot scraped
    before or at resolved_at. This represents Hydro Ottawa's final estimate
    at the time the outage was resolved. Outages with no etr_type snapshots
    at all are excluded from the coverage denominator entirely — only outages
    that had at least one snapshot with any non-null etr_type count toward M.

    Args:
        db:         Open SQLite connection.
        from_epoch: Start of range, inclusive (Unix epoch seconds).
        to_epoch:   End of range, inclusive (Unix epoch seconds).
        cause_code: Optional cause code to filter by.

    Returns:
        {
          "coverage": {"n": int, "m": int, "pct": float},
          "points": [{"fingerprint": str, "cause": str|None, "date": str,
                      "predicted_hours": float, "actual_hours": float,
                      "error_hours": float}, ...]
        }
    """
    cause_clause = "AND o.cause = ?" if cause_code else ""
    params = (from_epoch, to_epoch, cause_code) if cause_code else (from_epoch, to_epoch)

    # Denominator (M): resolved outages that had any non-null etr_type snapshot
    denom_sql = """
        SELECT COUNT(DISTINCT o.fingerprint)
        FROM outages o
        JOIN snapshots s ON s.id = o.first_seen_snapshot_id
        JOIN outage_snapshots os ON os.fingerprint = o.fingerprint
        WHERE o.resolved_at IS NOT NULL
          AND s.scraped_at BETWEEN ? AND ?
          AND os.etr_type IS NOT NULL
          {cause_clause}
    """.format(cause_clause=cause_clause)
    m = db.execute(denom_sql, params).fetchone()[0]

    # Numerator (N): resolved outages that had a usable etr_type='timestamp' snapshot
    numer_sql = """
        SELECT COUNT(DISTINCT o.fingerprint)
        FROM outages o
        JOIN snapshots s ON s.id = o.first_seen_snapshot_id
        JOIN outage_snapshots os ON os.fingerprint = o.fingerprint
        WHERE o.resolved_at IS NOT NULL
          AND s.scraped_at BETWEEN ? AND ?
          AND os.etr_type = 'timestamp'
          {cause_clause}
    """.format(cause_clause=cause_clause)
    n = db.execute(numer_sql, params).fetchone()[0]

    # Points query: one row per outage, using the last timestamp ETR before resolved_at.
    # Business rule: MAX(snapshot_id) among etr_type='timestamp' snapshots scraped
    # before or at resolved_at — consistent with export query MAX(snapshot_id) pattern.
    points_sql = """
        SELECT
            o.fingerprint,
            o.cause,
            date(o.resolved_at, 'unixepoch') AS resolved_date,
            os_etr.etr_timestamp,
            s_first.scraped_at AS outage_start_epoch,
            o.resolved_at
        FROM outages o
        JOIN snapshots s_first ON s_first.id = o.first_seen_snapshot_id
        JOIN outage_snapshots os_etr
             ON  os_etr.fingerprint = o.fingerprint
             AND os_etr.snapshot_id = (
                   SELECT MAX(os_inner.snapshot_id)
                   FROM outage_snapshots os_inner
                   JOIN snapshots s_inner ON s_inner.id = os_inner.snapshot_id
                   WHERE os_inner.fingerprint = o.fingerprint
                     AND os_inner.etr_type    = 'timestamp'
                     AND s_inner.scraped_at  <= o.resolved_at
             )
        WHERE o.resolved_at IS NOT NULL
          AND s_first.scraped_at BETWEEN ? AND ?
          {cause_clause}
    """.format(cause_clause=cause_clause)
    rows = db.execute(points_sql, params).fetchall()

    points = []
    for fingerprint, cause, resolved_date, etr_timestamp, outage_start_epoch, resolved_at in rows:
        predicted_hours = round((etr_timestamp - outage_start_epoch) / 3600.0, 2)
        actual_hours = round((resolved_at - outage_start_epoch) / 3600.0, 2)
        error_hours = round(predicted_hours - actual_hours, 2)
        points.append({
            "fingerprint": fingerprint,
            "cause": cause,
            "date": resolved_date,
            "predicted_hours": predicted_hours,
            "actual_hours": actual_hours,
            "error_hours": error_hours,
        })

    return {
        "coverage": {"n": n, "m": m, "pct": round(n / m * 100, 1) if m else 0.0},
        "points": points,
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
