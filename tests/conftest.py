"""
Shared pytest fixtures for hydro-ottawa test suite.
"""
import json
import sqlite3
import pytest


@pytest.fixture
def db_conn(tmp_path):
    """File-based SQLite connection initialized via init_db (WAL requires file-based DB)."""
    from scraper.storage import init_db  # lazy import — scraper.storage added in plan 01-03
    db_path = str(tmp_path / "test_outages.db")
    conn = init_db(db_path)
    yield conn
    conn.close()


@pytest.fixture
def sample_marker_json():
    """Realistic raw JSON string for a Kubra outage marker."""
    return json.dumps({
        "id": "marker-001",
        "start_time": "2026-03-11T14:00:00Z",
        "cause": "STORMWIND",
        "crew_status": "ENROUTE",
        "cust_a": {"val": 42},
        "etr": "2026-03-11T18:00:00Z",
        "latitude": 45.3895,
        "longitude": -75.6972,
        "n": 1,
    })
