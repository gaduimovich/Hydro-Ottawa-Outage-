"""
tests/test_analytics_queries.py — Shape contract tests for dashboard/analytics_queries.py.

Verifies that all four analytics query functions return the documented response shapes.
"""
import sqlite3
import pytest

from dashboard.analytics_queries import (
    outage_frequency,
    cause_breakdown,
    area_rankings,
    cause_filter_options,
    etr_accuracy,
)
from dashboard.neighbourhoods import lookup


@pytest.fixture
def db(tmp_path):
    """File-based SQLite connection initialized via init_db."""
    from scraper.storage import init_db
    db_path = str(tmp_path / "test_analytics.db")
    conn = init_db(db_path)
    yield conn
    conn.close()


# ---------------------------------------------------------------------------
# outage_frequency
# ---------------------------------------------------------------------------

def test_outage_frequency_shape(db):
    result = outage_frequency(db, 0, 9999999999)
    assert "buckets" in result
    assert isinstance(result["buckets"], list)
    for bucket in result["buckets"]:
        assert "date" in bucket
        assert isinstance(bucket["date"], str)
        assert "count" in bucket
        assert isinstance(bucket["count"], int)


def test_outage_frequency_with_cause_code(db):
    result = outage_frequency(db, 0, 9999999999, cause_code="OH_TREE")
    assert "buckets" in result
    assert isinstance(result["buckets"], list)
    for bucket in result["buckets"]:
        assert "date" in bucket
        assert isinstance(bucket["date"], str)
        assert "count" in bucket
        assert isinstance(bucket["count"], int)


# ---------------------------------------------------------------------------
# cause_breakdown
# ---------------------------------------------------------------------------

def test_cause_breakdown_shape(db):
    result = cause_breakdown(db, 0, 9999999999)
    assert "breakdown" in result
    assert isinstance(result["breakdown"], list)
    for item in result["breakdown"]:
        assert "cause" in item
        assert "count" in item
        assert isinstance(item["count"], int)


def test_cause_breakdown_with_cause_code(db):
    result = cause_breakdown(db, 0, 9999999999, cause_code="OH_TREE")
    assert "breakdown" in result
    assert isinstance(result["breakdown"], list)


# ---------------------------------------------------------------------------
# area_rankings
# ---------------------------------------------------------------------------

def test_area_rankings_shape(db):
    result = area_rankings(db, 0, 9999999999)
    assert "rankings" in result
    assert isinstance(result["rankings"], list)
    for item in result["rankings"]:
        assert "area" in item
        assert isinstance(item["area"], str)
        assert "count" in item
        assert isinstance(item["count"], int)


def test_area_rankings_with_cause_code(db):
    result = area_rankings(db, 0, 9999999999, cause_code="OH_TREE")
    assert "rankings" in result
    assert isinstance(result["rankings"], list)


# ---------------------------------------------------------------------------
# cause_filter_options
# ---------------------------------------------------------------------------

def test_cause_filter_options_shape(db):
    result = cause_filter_options(db)
    assert "causes" in result
    assert isinstance(result["causes"], list)


def test_cause_filter_options_empty_db(db):
    result = cause_filter_options(db)
    assert result == {"causes": []}


def test_cause_filter_options_with_data(db):
    # Insert a snapshot first (required FK), then an outage with a known cause
    db.execute(
        "INSERT INTO snapshots (scraped_at, markers_fetched) VALUES (1000000, 1)"
    )
    snapshot_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    db.execute(
        """
        INSERT INTO outages (fingerprint, first_seen_snapshot_id, start_time, cause)
        VALUES ('fp-test-001', ?, '2026-01-01T00:00:00Z', 'OH_TREE')
        """,
        (snapshot_id,),
    )
    db.commit()
    result = cause_filter_options(db)
    assert "causes" in result
    assert "OH_TREE" in result["causes"]


# ---------------------------------------------------------------------------
# Behavioral tests — fixture helper
# ---------------------------------------------------------------------------

def seed_outage(db, fingerprint, scraped_at, cause=None, lat=None, lng=None):
    """Insert a snapshot row and an outage row in one call.

    Returns the snapshot id for the inserted snapshot.
    """
    db.execute(
        "INSERT INTO snapshots (scraped_at, markers_fetched) VALUES (?, 1)",
        (scraped_at,),
    )
    snapshot_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    lat_rounded = round(lat, 4) if lat is not None else None
    lng_rounded = round(lng, 4) if lng is not None else None
    db.execute(
        """
        INSERT INTO outages
            (fingerprint, first_seen_snapshot_id, start_time, cause,
             lat, lng, lat_rounded, lng_rounded)
        VALUES (?, ?, '2026-01-01T00:00:00Z', ?, ?, ?, ?, ?)
        """,
        (fingerprint, snapshot_id, cause, lat, lng, lat_rounded, lng_rounded),
    )
    db.commit()
    return snapshot_id


# ---------------------------------------------------------------------------
# outage_frequency behavioral tests
# ---------------------------------------------------------------------------

def test_outage_frequency_range_boundary(db):
    """Only outages whose first_seen_snapshot scraped_at falls within the range
    should be returned."""
    seed_outage(db, "fp-freq-001", scraped_at=1000, cause="OH_TREE", lat=45.39, lng=-75.70)
    seed_outage(db, "fp-freq-002", scraped_at=2000, cause="OH_TREE", lat=45.39, lng=-75.70)

    result_early = outage_frequency(db, 900, 1500)
    dates_early = [b["date"] for b in result_early["buckets"]]
    # The epoch-1000 outage is at 1970-01-01 in unixepoch; just check count
    total_early = sum(b["count"] for b in result_early["buckets"])
    assert total_early == 1, f"Expected 1 outage in [900,1500], got {total_early}"

    result_late = outage_frequency(db, 1500, 2500)
    total_late = sum(b["count"] for b in result_late["buckets"])
    assert total_late == 1, f"Expected 1 outage in [1500,2500], got {total_late}"


def test_outage_frequency_cause_filter(db):
    """Filter by cause_code returns only matching outages."""
    seed_outage(db, "fp-freq-003", scraped_at=1000, cause="OH_TREE", lat=45.39, lng=-75.70)
    seed_outage(db, "fp-freq-004", scraped_at=1100, cause="SW_OP", lat=45.41, lng=-75.68)

    result = outage_frequency(db, 0, 9999999999, cause_code="OH_TREE")
    total = sum(b["count"] for b in result["buckets"])
    assert total == 1, f"Expected 1 OH_TREE outage, got {total}"


# ---------------------------------------------------------------------------
# cause_breakdown behavioral tests
# ---------------------------------------------------------------------------

def test_cause_breakdown_null_becomes_unknown(db):
    """An outage with cause=NULL should appear as 'Unknown' in the breakdown."""
    seed_outage(db, "fp-cause-001", scraped_at=1000, cause=None, lat=45.39, lng=-75.70)

    result = cause_breakdown(db, 0, 9999999999)
    causes = [item["cause"] for item in result["breakdown"]]
    assert "Unknown" in causes, f"Expected 'Unknown' in {causes}"
    assert None not in causes, f"None should not appear raw in {causes}"


def test_cause_breakdown_cause_filter(db):
    """Filter by cause_code returns only that cause row."""
    seed_outage(db, "fp-cause-002", scraped_at=1000, cause="OH_TREE", lat=45.39, lng=-75.70)
    seed_outage(db, "fp-cause-003", scraped_at=1100, cause="SW_OP", lat=45.41, lng=-75.68)

    result = cause_breakdown(db, 0, 9999999999, cause_code="OH_TREE")
    causes = [item["cause"] for item in result["breakdown"]]
    assert causes == ["OH_TREE"], f"Expected only OH_TREE, got {causes}"


# ---------------------------------------------------------------------------
# area_rankings behavioral tests
# ---------------------------------------------------------------------------

def test_area_rankings_excludes_null_coords(db):
    """Outages with NULL lat/lng must not appear in area rankings."""
    seed_outage(db, "fp-area-001", scraped_at=1000, cause="OH_TREE", lat=None, lng=None)

    result = area_rankings(db, 0, 9999999999)
    assert result["rankings"] == [], f"Expected empty rankings, got {result['rankings']}"


def test_area_rankings_cause_filter(db):
    """Filter by cause returns only matching areas."""
    seed_outage(db, "fp-area-002", scraped_at=1000, cause="OH_TREE", lat=45.39, lng=-75.70)
    seed_outage(db, "fp-area-003", scraped_at=1100, cause="SW_OP", lat=45.41, lng=-75.68)

    result = area_rankings(db, 0, 9999999999, cause_code="OH_TREE")
    assert len(result["rankings"]) == 1, f"Expected 1 area, got {result['rankings']}"
    # The area label should be a non-empty string (neighbourhood name or coord fallback)
    assert isinstance(result["rankings"][0]["area"], str)
    assert result["rankings"][0]["area"] != ""


# ---------------------------------------------------------------------------
# LIMIT 500 structural test
# ---------------------------------------------------------------------------

def test_all_functions_cap_at_500(db):
    """Verify that LIMIT 500 is present in the SQL (structural test)."""
    import inspect
    from dashboard import analytics_queries as aq

    src = inspect.getsource(aq)
    assert src.count("LIMIT 500") >= 3, (
        "Expected LIMIT 500 to appear at least 3 times in analytics_queries.py "
        f"(once per stub function). Found: {src.count('LIMIT 500')}"
    )


# ---------------------------------------------------------------------------
# duration_histogram tests (Phase 7 - ANLY-04)
# ---------------------------------------------------------------------------

from dashboard.analytics_queries import duration_histogram, daily_outage_counts  # noqa: E402


def seed_resolved_outage(db, fingerprint, scraped_at, resolved_at, cause=None):
    """Insert a snapshot + resolved outage row."""
    db.execute(
        "INSERT INTO snapshots (scraped_at, markers_fetched) VALUES (?, 1)",
        (scraped_at,),
    )
    snapshot_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    db.execute(
        """
        INSERT INTO outages
            (fingerprint, first_seen_snapshot_id, start_time, cause, resolved_at)
        VALUES (?, ?, '2026-01-01T00:00:00Z', ?, ?)
        """,
        (fingerprint, snapshot_id, cause, resolved_at),
    )
    db.commit()
    return snapshot_id


def test_duration_histogram_shape(db):
    """duration_histogram returns {"buckets": [...]} with exactly 5 items, each with label and count."""
    result = duration_histogram(db, 0, 9999999999)
    assert "buckets" in result
    assert len(result["buckets"]) == 5
    for bucket in result["buckets"]:
        assert "label" in bucket
        assert isinstance(bucket["label"], str)
        assert "count" in bucket
        assert isinstance(bucket["count"], int)


def test_duration_histogram_ordering(db):
    """Buckets always returned in order: <5m, 5m-1h, 1-4h, 4-12h, 12h+."""
    result = duration_histogram(db, 0, 9999999999)
    labels = [b["label"] for b in result["buckets"]]
    assert labels == ["<5m", "5m-1h", "1-4h", "4-12h", "12h+"]


def test_duration_histogram_includes_ongoing(db):
    """Outages with resolved_at=NULL are bucketed using current time."""
    # Insert an unresolved outage
    db.execute("INSERT INTO snapshots (scraped_at, markers_fetched) VALUES (1000, 1)")
    snapshot_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    db.execute(
        """
        INSERT INTO outages (fingerprint, first_seen_snapshot_id, start_time, cause)
        VALUES ('fp-ongoing-001', ?, '2026-01-01T00:00:00Z', NULL)
        """,
        (snapshot_id,),
    )
    db.commit()
    result = duration_histogram(db, 0, 9999999999)
    total = sum(b["count"] for b in result["buckets"])
    assert total == 1, f"Ongoing outage should appear in histogram, got total={total}"


def test_duration_histogram_cause_filter(db):
    """Passing cause_code narrows results to that cause only."""
    # Seed a 30-minute (1800s) OH_TREE outage (5m-1h bucket) and a SW_OP outage
    seed_resolved_outage(db, "fp-hist-001", scraped_at=1000, resolved_at=2800, cause="OH_TREE")
    seed_resolved_outage(db, "fp-hist-002", scraped_at=2000, resolved_at=3800, cause="SW_OP")

    result = duration_histogram(db, 0, 9999999999, cause_code="OH_TREE")
    total = sum(b["count"] for b in result["buckets"])
    assert total == 1, f"Expected 1 OH_TREE outage in histogram, got {total}"


# ---------------------------------------------------------------------------
# daily_outage_counts tests (Phase 7 - VIZN-01)
# ---------------------------------------------------------------------------


def test_daily_counts_excludes_gap_days(db):
    """Days with no snapshot activity are absent from the result."""
    # Only seed one day (epoch 86400 = 1970-01-02)
    db.execute("INSERT INTO snapshots (scraped_at, markers_fetched) VALUES (86400, 1)")
    db.commit()
    result = daily_outage_counts(db, 0, 9999999999)
    # Only one day should appear
    assert len(result["days"]) == 1
    assert result["days"][0]["date"] == "1970-01-02"


def test_daily_counts_zero_outage_day(db):
    """Days with snapshots but no outages return count=0, not absent."""
    db.execute("INSERT INTO snapshots (scraped_at, markers_fetched) VALUES (86400, 1)")
    db.commit()
    result = daily_outage_counts(db, 0, 9999999999)
    assert len(result["days"]) == 1
    assert result["days"][0]["count"] == 0


def test_daily_counts_cause_filter(db):
    """Passing cause_code filters to matching outages only; zero-count day still appears."""
    db.execute("INSERT INTO snapshots (scraped_at, markers_fetched) VALUES (86400, 1)")
    snapshot_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    db.execute(
        """
        INSERT INTO outages (fingerprint, first_seen_snapshot_id, start_time, cause)
        VALUES ('fp-daily-001', ?, '2026-01-01T00:00:00Z', 'SW_OP')
        """,
        (snapshot_id,),
    )
    db.commit()
    # Filter for OH_TREE — day still appears but with count=0
    result = daily_outage_counts(db, 0, 9999999999, cause_code="OH_TREE")
    assert len(result["days"]) == 1, "Day with snapshot should appear even when cause filter matches nothing"
    assert result["days"][0]["count"] == 0


# ---------------------------------------------------------------------------
# neighbourhood lookup tests (quick-2)
# ---------------------------------------------------------------------------


def test_neighbourhood_lookup_known_coord():
    """lookup() returns known neighbourhood name for a mapped coordinate."""
    result = lookup(45.42, -75.69)
    assert result == "Centretown/Downtown", f"Expected 'Centretown/Downtown', got {result!r}"


def test_neighbourhood_lookup_fallback():
    """lookup() returns formatted coordinate string for unmapped coordinate."""
    result = lookup(46.0, -74.0)
    assert result == "46.0, -74.0", f"Expected '46.0, -74.0', got {result!r}"


def test_area_rankings_aggregates_by_neighbourhood(db):
    """Three outages with coords that round to same 1-decimal cell aggregate into one entry."""
    # All three round to (45.4, -75.7) -> "Centretown/Downtown"
    seed_outage(db, "fp-nb-001", scraped_at=1000, lat=45.42, lng=-75.69)
    seed_outage(db, "fp-nb-002", scraped_at=1001, lat=45.38, lng=-75.71)
    seed_outage(db, "fp-nb-003", scraped_at=1002, lat=45.40, lng=-75.70)

    result = area_rankings(db, 0, 9999999999)
    assert len(result["rankings"]) == 1, f"Expected 1 aggregated area, got {result['rankings']}"
    entry = result["rankings"][0]
    assert entry["count"] == 3, f"Expected count=3, got {entry['count']}"
    assert entry["area"] == "Centretown/Downtown", f"Expected neighbourhood name, got {entry['area']!r}"


# ---------------------------------------------------------------------------
# etr_accuracy tests (Phase 8 - ANLY-03)
# ---------------------------------------------------------------------------


def seed_etr_outage(db, fingerprint, scraped_at, resolved_at, etr_timestamp, cause=None,
                    etr_type="timestamp", extra_snapshots=None):
    """Insert snapshot, outage, outage_snapshot with ETR data.

    extra_snapshots: list of (scraped_at, etr_type, etr_timestamp) tuples for additional snapshots.
    Returns (snapshot_id, outage_snapshot_id).
    """
    db.execute(
        "INSERT INTO snapshots (scraped_at, markers_fetched) VALUES (?, 1)",
        (scraped_at,),
    )
    snapshot_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    db.execute(
        """
        INSERT INTO outages
            (fingerprint, first_seen_snapshot_id, start_time, cause, resolved_at)
        VALUES (?, ?, '2026-01-01T00:00:00Z', ?, ?)
        """,
        (fingerprint, snapshot_id, cause, resolved_at),
    )
    db.execute(
        """
        INSERT INTO outage_snapshots (fingerprint, snapshot_id, etr_type, etr_timestamp, raw_json)
        VALUES (?, ?, ?, ?, '{}')
        """,
        (fingerprint, snapshot_id, etr_type, etr_timestamp),
    )
    if extra_snapshots:
        for (extra_scraped_at, extra_etr_type, extra_etr_timestamp) in extra_snapshots:
            db.execute(
                "INSERT INTO snapshots (scraped_at, markers_fetched) VALUES (?, 1)",
                (extra_scraped_at,),
            )
            extra_snap_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
            db.execute(
                """
                INSERT INTO outage_snapshots (fingerprint, snapshot_id, etr_type, etr_timestamp, raw_json)
                VALUES (?, ?, ?, ?, '{}')
                """,
                (fingerprint, extra_snap_id, extra_etr_type, extra_etr_timestamp),
            )
    db.commit()
    return snapshot_id


def test_etr_accuracy_returns_shape(db):
    """etr_accuracy() returns dict with 'coverage' (n, m, pct) and 'points' list."""
    seed_etr_outage(
        db, "fp-etr-001",
        scraped_at=1000000,
        resolved_at=1003600,
        etr_timestamp=1004000,
        cause="OH_TREE",
    )
    result = etr_accuracy(db, 0, 9999999999)
    assert "coverage" in result
    assert "points" in result
    cov = result["coverage"]
    assert "n" in cov and "m" in cov and "pct" in cov
    assert isinstance(cov["n"], int)
    assert isinstance(cov["m"], int)
    assert isinstance(cov["pct"], float)
    assert isinstance(result["points"], list)
    if result["points"]:
        pt = result["points"][0]
        for key in ("fingerprint", "cause", "date", "predicted_hours", "actual_hours", "error_hours"):
            assert key in pt, f"Missing key: {key}"


def test_etr_accuracy_coverage_calculation(db):
    """With 2 resolved outages both having etr_type='timestamp', coverage is n=2, m=2, pct=100.0."""
    seed_etr_outage(db, "fp-etr-002", scraped_at=1000000, resolved_at=1003600, etr_timestamp=1004000)
    seed_etr_outage(db, "fp-etr-003", scraped_at=1100000, resolved_at=1103600, etr_timestamp=1104000)
    result = etr_accuracy(db, 0, 9999999999)
    assert result["coverage"]["n"] == 2
    assert result["coverage"]["m"] == 2
    assert result["coverage"]["pct"] == 100.0


def test_etr_accuracy_excludes_no_etr_outages_from_denominator(db):
    """Outages with no etr_type snapshots at all are excluded from denominator M."""
    # Outage with etr_type='timestamp' — counts in both n and m
    seed_etr_outage(db, "fp-etr-004", scraped_at=1000000, resolved_at=1003600, etr_timestamp=1004000)
    # Outage with no etr_type snapshot at all (insert only outage row, no outage_snapshot)
    db.execute("INSERT INTO snapshots (scraped_at, markers_fetched) VALUES (?, 1)", (1200000,))
    no_etr_snap_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    db.execute(
        """
        INSERT INTO outages (fingerprint, first_seen_snapshot_id, start_time, cause, resolved_at)
        VALUES ('fp-etr-no-etr', ?, '2026-01-01T00:00:00Z', NULL, 1203600)
        """,
        (no_etr_snap_id,),
    )
    db.commit()
    result = etr_accuracy(db, 0, 9999999999)
    # fp-etr-no-etr has no outage_snapshots at all — excluded from m
    assert result["coverage"]["m"] == 1, f"Expected m=1, got m={result['coverage']['m']}"
    assert result["coverage"]["n"] == 1


def test_etr_accuracy_cause_filter(db):
    """Passing cause_code filters points to only matching cause."""
    seed_etr_outage(db, "fp-etr-005", scraped_at=1000000, resolved_at=1003600,
                    etr_timestamp=1004000, cause="OH_TREE")
    seed_etr_outage(db, "fp-etr-006", scraped_at=1100000, resolved_at=1103600,
                    etr_timestamp=1104000, cause="SW_OP")
    result = etr_accuracy(db, 0, 9999999999, cause_code="OH_TREE")
    causes = [pt["cause"] for pt in result["points"]]
    assert all(c == "OH_TREE" for c in causes), f"Expected only OH_TREE, got {causes}"
    assert result["coverage"]["n"] == 1
    assert result["coverage"]["m"] == 1


def test_etr_accuracy_uses_last_timestamp_before_resolution(db):
    """When outage has multiple snapshots, uses the one from the latest snapshot before resolved_at."""
    # resolved_at=1003600
    # snapshot1: scraped_at=1000000, etr_type='timestamp', etr_timestamp=1005000 (earlier snapshot)
    # snapshot2: scraped_at=1002000, etr_type='timestamp', etr_timestamp=1006000 (later, but before resolved)
    # snapshot3: scraped_at=1009000, etr_type='timestamp', etr_timestamp=1010000 (AFTER resolved — excluded)
    seed_etr_outage(
        db, "fp-etr-007",
        scraped_at=1000000,
        resolved_at=1003600,
        etr_timestamp=1005000,  # first snapshot ETR
        cause="OH_TREE",
        extra_snapshots=[
            (1002000, "timestamp", 1006000),   # second snapshot — should be selected (latest before resolved)
            (1009000, "timestamp", 1010000),   # after resolution — must be excluded
        ],
    )
    result = etr_accuracy(db, 0, 9999999999)
    assert len(result["points"]) == 1
    pt = result["points"][0]
    # predicted_hours based on etr_timestamp=1006000 from snapshot at 1002000
    # outage_start_epoch = scraped_at of first snapshot = 1000000
    # predicted_hours = (1006000 - 1000000) / 3600 = 1.6667 hours
    expected_predicted = round((1006000 - 1000000) / 3600.0, 2)
    assert pt["predicted_hours"] == expected_predicted, (
        f"Expected predicted_hours={expected_predicted}, got {pt['predicted_hours']}"
    )


def test_api_etr_accuracy_200(db):
    """Placeholder — route test is in test_analytics_routes.py."""
    pass
