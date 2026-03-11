"""
Integration tests for run_scraper.py pipeline.

Uses pytest-httpx to mock all Kubra endpoints.
Tests full pipeline and failure scenarios.
"""
import json
import sqlite3
import pytest
from pytest_httpx import HTTPXMock

from scraper.storage import init_db
from scraper.state import get_state


# ---------------------------------------------------------------------------
# Fixtures / helpers
# ---------------------------------------------------------------------------

INSTANCE_ID = "aaaaaaaa-1111-2222-3333-bbbbbbbbbbbb"
VIEW_ID = "cccccccc-4444-5555-6666-dddddddddddd"
DEPLOYMENT_ID = "eeeeeeee-7777-8888-9999-ffffffffffff"
REPORT_UUID = "11111111-aaaa-bbbb-cccc-222222222222"
GENERATION_PATH = "data/2026/03/11/14"

BOOTSTRAP_HTML = f"""
<html><body>
<script>
window.__kubra__ = {{
  "instanceId": "{INSTANCE_ID}",
  "viewId": "{VIEW_ID}"
}};
</script>
</body></html>
"""

CURRENT_STATE_RESPONSE = {
    "stormcenterDeploymentId": DEPLOYMENT_ID,
    "data": {
        "interval_generation_data": GENERATION_PATH,
        "cluster_interval_generation_data": f"cluster-data/{{qkh}}/intid/{GENERATION_PATH}",
    },
    "updatedAt": 1773260000000,
}

CONFIG_RESPONSE = {
    "config": {
        "layers": {
            "data": {
                "interval_generation_data": [
                    {"id": REPORT_UUID, "type": "CLUSTER_LAYER_V2"},
                ]
            }
        }
    }
}

MARKER = {
    "id": "marker-001",
    "desc": {
        "start_time": "2026-03-11T14:00:00Z",
        "cause": {"EN-US": "Storm/Wind", "orig": "STORMWIND", "fr-CA": "Tempête"},
        "crew_status": {"EN-US": "En route", "orig": "ENROUTE", "fr-CA": "En route"},
        "cust_a": {"val": 5, "mask": 10},
        "etr": "2026-03-11T18:00:00Z",
        "n_out": 1,
        "cluster": False,
    },
    "geom": {
        "p": ["oi~sGbczlM"],  # decodes to (45.38024, -75.66914)
    },
}

CLUSTER_TEMPLATE = f"cluster-data/{{qkh}}/intid/{GENERATION_PATH}"

TILE_RESPONSE = {
    "file_data": [MARKER]
}


def _tile_url_for(quadkey: str) -> str:
    """Construct expected tile URL using cluster generation template."""
    qkh = quadkey[-3:][::-1]
    base = CLUSTER_TEMPLATE.replace("{qkh}", qkh)
    return f"https://kubra.io/{base}/public/{REPORT_UUID}/{quadkey}.json"


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_full_pipeline(tmp_path, httpx_mock: HTTPXMock):
    """
    Full scrape pipeline: bootstrap -> currentState -> config -> tiles -> store.

    Asserts:
    - snapshot row exists
    - outage row exists with correct fingerprint
    - outage_snapshot row has raw_json
    - scraper_state has cached instance_id, view_id, deployment_id, generation_path
    - scraper_metrics has a success row (error_count=0, markers_fetched=1)
    """
    from run_scraper import run_once

    db_path = str(tmp_path / "test.db")
    conn = init_db(db_path)

    # Bootstrap (verify=False client → hydroottawa.com)
    httpx_mock.add_response(
        url="https://outages.hydroottawa.com",
        text=BOOTSTRAP_HTML,
        status_code=200,
    )
    # currentState
    httpx_mock.add_response(
        url=f"https://kubra.io/stormcenter/api/v1/stormcenters/{INSTANCE_ID}/views/{VIEW_ID}/currentState?preview=false",
        json=CURRENT_STATE_RESPONSE,
        status_code=200,
    )
    # configuration
    httpx_mock.add_response(
        url=f"https://kubra.io/stormcenter/api/v1/stormcenters/{INSTANCE_ID}/views/{VIEW_ID}/configuration/{DEPLOYMENT_ID}?preview=false",
        json=CONFIG_RESPONSE,
        status_code=200,
    )

    # Tile requests — mock all Ottawa quadkeys; first returns a marker, rest 404
    import mercantile
    OTTAWA_BBOX = (-76.4, 45.1, -75.0, 45.7)
    tiles = list(mercantile.tiles(*OTTAWA_BBOX, zooms=11))
    quadkeys = [mercantile.quadkey(t) for t in tiles]

    first_tile_url = _tile_url_for(quadkeys[0])
    httpx_mock.add_response(
        url=first_tile_url,
        json=TILE_RESPONSE,
        status_code=200,
    )
    for qk in quadkeys[1:]:
        httpx_mock.add_response(
            url=_tile_url_for(qk),
            status_code=404,
        )

    from scraper.kubra_client import KubraClient
    client = KubraClient(throttle_min_ms=0, throttle_max_ms=0)

    run_once(db_path=db_path, client=client, conn=conn)

    # Verify snapshot created
    row = conn.execute("SELECT id, markers_fetched FROM snapshots").fetchone()
    assert row is not None, "Expected a snapshot row"
    snapshot_id = row[0]
    assert row[1] == 1, f"Expected markers_fetched=1, got {row[1]}"

    # Verify outage row
    outage = conn.execute("SELECT fingerprint, start_time, cause FROM outages").fetchone()
    assert outage is not None, "Expected an outage row"
    assert outage[1] == "2026-03-11T14:00:00Z"
    assert outage[2] == "STORMWIND"

    # Verify outage_snapshot row has raw_json
    os_row = conn.execute(
        "SELECT raw_json FROM outage_snapshots WHERE snapshot_id = ?",
        (snapshot_id,)
    ).fetchone()
    assert os_row is not None, "Expected outage_snapshot row"
    raw = json.loads(os_row[0])
    assert raw["id"] == "marker-001"

    # Verify scraper_state cached stable values
    assert get_state(conn, "instance_id") == INSTANCE_ID
    assert get_state(conn, "view_id") == VIEW_ID
    assert get_state(conn, "deployment_id") == DEPLOYMENT_ID
    assert get_state(conn, "last_generation_path") == GENERATION_PATH

    # Verify metrics — success row
    metric = conn.execute(
        "SELECT error_count, markers_fetched FROM scraper_metrics"
    ).fetchone()
    assert metric is not None, "Expected a scraper_metrics row"
    assert metric[0] == 0, f"Expected error_count=0, got {metric[0]}"
    assert metric[1] == 1, f"Expected markers_fetched=1, got {metric[1]}"

    conn.close()


def test_bootstrap_failure_records_metric(tmp_path, httpx_mock: HTTPXMock):
    """
    Bootstrap failure should record a scraper_metrics row with error_count=1.
    """
    from run_scraper import run_once
    from scraper.kubra_client import KubraClient, BootstrapError

    db_path = str(tmp_path / "test_fail.db")
    conn = init_db(db_path)

    # Bootstrap returns HTML without any GUIDs — forces BootstrapError
    httpx_mock.add_response(
        url="https://outages.hydroottawa.com",
        text="<html>No config here</html>",
        status_code=200,
    )

    client = KubraClient(throttle_min_ms=0, throttle_max_ms=0)

    with pytest.raises(BootstrapError):
        run_once(db_path=db_path, client=client, conn=conn)

    # Metrics should have been recorded with error_count=1
    metric = conn.execute(
        "SELECT error_count, markers_fetched FROM scraper_metrics"
    ).fetchone()
    assert metric is not None, "Expected a scraper_metrics row even on failure"
    assert metric[0] == 1, f"Expected error_count=1, got {metric[0]}"
    assert metric[1] == 0, f"Expected markers_fetched=0, got {metric[1]}"

    conn.close()
