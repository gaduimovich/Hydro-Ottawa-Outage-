"""
Tests for scraper/kubra_client.py

Using pytest-httpx to mock all HTTP calls.
"""
import pytest
import httpx

from scraper.kubra_client import KubraClient, BootstrapError


# ---- Shared mock data ----

MOCK_INSTANCE_ID = "a1b2c3d4-e5f6-7890-abcd-ef1234567890"
MOCK_VIEW_ID = "bbbb1111-cccc-2222-dddd-eeee33334444"

MOCK_BOOTSTRAP_HTML = f"""<!DOCTYPE html>
<html>
<head><title>Hydro Ottawa Outages</title></head>
<body>
<script>
  instanceId: '{MOCK_INSTANCE_ID}',
  viewId: '{MOCK_VIEW_ID}',
</script>
</body>
</html>"""

MOCK_BOOTSTRAP_HTML_JSON = f"""<!DOCTYPE html>
<html>
<body>
<script>
window.__KUBRA_CONFIG__ = {{
  "instanceId": "{MOCK_INSTANCE_ID}",
  "viewId": "{MOCK_VIEW_ID}"
}};
</script>
</body>
</html>"""

MOCK_CURRENT_STATE = {
    "stormcenterDeploymentId": "deploy-uuid-1234",
    "data": {
        "interval_generation_data": "data/path/gen-20240101-120000",
        "cluster_interval_generation_data": "cluster-data/{qkh}/intid/data/path/gen-20240101-120000",
    },
    "updatedAt": 1704110400000,
}

MOCK_CONFIGURATION = {
    "config": {
        "layers": {
            "data": {
                "interval_generation_data": [
                    {"id": "uuid-report-001", "type": "cluster"},
                    {"id": "uuid-report-002", "type": "metadata"},
                ]
            }
        }
    }
}

MOCK_TILE_RESPONSE = {
    "file_data": [
        {"id": "marker-1", "desc": {"cause": {"orig": "TREE"}}, "geom": {"p": ["oi~sGbczlM"]}},
        {"id": "marker-2", "desc": {"cause": {"orig": "EQUIPMENT"}}, "geom": {"p": ["g{}sGlmzlM"]}},
    ]
}


# ---- Tests ----


def test_bootstrap_parse(httpx_mock):
    """Bootstrap parses instanceId and viewId from mocked HTML."""
    httpx_mock.add_response(
        url="https://outages.hydroottawa.com",
        text=MOCK_BOOTSTRAP_HTML,
        status_code=200,
    )

    client = KubraClient()
    instance_id, view_id = client.bootstrap()

    assert instance_id == MOCK_INSTANCE_ID
    assert view_id == MOCK_VIEW_ID

    client.close()


def test_bootstrap_parse_json_format(httpx_mock):
    """Bootstrap also handles JSON-style double-quoted config."""
    httpx_mock.add_response(
        url="https://outages.hydroottawa.com",
        text=MOCK_BOOTSTRAP_HTML_JSON,
        status_code=200,
    )

    client = KubraClient()
    instance_id, view_id = client.bootstrap()

    assert instance_id == MOCK_INSTANCE_ID
    assert view_id == MOCK_VIEW_ID

    client.close()


def test_bootstrap_failure_halts(httpx_mock):
    """Non-200 or missing IDs raises BootstrapError — no fallback."""
    httpx_mock.add_response(
        url="https://outages.hydroottawa.com",
        text="<html><body>Service unavailable</body></html>",
        status_code=503,
    )

    client = KubraClient()
    with pytest.raises(BootstrapError):
        client.bootstrap()

    client.close()


def test_bootstrap_missing_ids_raises(httpx_mock):
    """200 response without instanceId/viewId raises BootstrapError."""
    httpx_mock.add_response(
        url="https://outages.hydroottawa.com",
        text="<html><body>No config here</body></html>",
        status_code=200,
    )

    client = KubraClient()
    with pytest.raises(BootstrapError):
        client.bootstrap()

    client.close()


def test_ssl_client_scoping():
    """bootstrap_client has verify=False, kubra_client has verify=True."""
    client = KubraClient()

    # bootstrap_client should have ssl_context or verify=False
    assert client.bootstrap_client._transport._pool._ssl_context is not None
    # The bootstrap client is created with verify=False — we check that its
    # SSL context does NOT verify certificates (verify=False means no CA check)
    assert client.bootstrap_client._transport._pool._ssl_context.check_hostname is False

    # kubra_client should verify=True (default) — ssl_context checks hostname
    assert client.kubra_client._transport._pool._ssl_context.check_hostname is True

    client.close()


def test_current_state_parse(httpx_mock):
    """currentState response yields deploymentId, generation_path, updated_at."""
    instance_id = MOCK_INSTANCE_ID
    view_id = MOCK_VIEW_ID
    url = f"https://kubra.io/stormcenter/api/v1/stormcenters/{instance_id}/views/{view_id}/currentState?preview=false"

    httpx_mock.add_response(url=url, json=MOCK_CURRENT_STATE, status_code=200)

    client = KubraClient()
    result = client.fetch_current_state(instance_id, view_id)

    assert result["deployment_id"] == "deploy-uuid-1234"
    assert result["generation_path"] == "data/path/gen-20240101-120000"
    assert result["updated_at"] == 1704110400000

    client.close()


def test_current_state_retry(httpx_mock):
    """fetch_current_state retries twice then succeeds on third attempt."""
    instance_id = MOCK_INSTANCE_ID
    view_id = MOCK_VIEW_ID
    url = f"https://kubra.io/stormcenter/api/v1/stormcenters/{instance_id}/views/{view_id}/currentState?preview=false"

    # Two failures then a success
    httpx_mock.add_response(url=url, status_code=503)
    httpx_mock.add_response(url=url, status_code=503)
    httpx_mock.add_response(url=url, json=MOCK_CURRENT_STATE, status_code=200)

    client = KubraClient(retry_base_delay=0.0)  # no sleep in tests
    result = client.fetch_current_state(instance_id, view_id)

    assert result["deployment_id"] == "deploy-uuid-1234"

    client.close()


def test_config_parse(httpx_mock):
    """Configuration response yields list of report UUIDs."""
    instance_id = MOCK_INSTANCE_ID
    view_id = MOCK_VIEW_ID
    deployment_id = "deploy-uuid-1234"
    url = f"https://kubra.io/stormcenter/api/v1/stormcenters/{instance_id}/views/{view_id}/configuration/{deployment_id}?preview=false"

    httpx_mock.add_response(url=url, json=MOCK_CONFIGURATION, status_code=200)

    client = KubraClient()
    result = client.fetch_configuration(instance_id, view_id, deployment_id)

    assert "report_uuids" in result
    assert "uuid-report-001" in result["report_uuids"]
    assert "uuid-report-002" in result["report_uuids"]

    client.close()


def test_tile_url_qkh():
    """Quadkey '0313102310' produces qkh '013', correct full URL."""
    client = KubraClient()
    quadkey = "0313102310"
    url = client.build_tile_url("cluster-data/{qkh}/uuid/data/path/gen", "layer-uuid", quadkey)

    # qkh = last 3 chars reversed: "310"[::-1] = "013"
    assert "/013/" in url
    assert url.endswith(f"/{quadkey}.json")
    assert "https://kubra.io/" in url
    assert "{qkh}" not in url  # template must be resolved

    client.close()


def test_tile_404_returns_empty(httpx_mock):
    """404 response returns empty list — not an exception."""
    data_path = "cluster-data/{qkh}/uuid/data/path/gen"
    layer_id = "layer-uuid"
    quadkey = "031310"

    client = KubraClient()
    url = client.build_tile_url(data_path, layer_id, quadkey)
    httpx_mock.add_response(url=url, status_code=404)

    result = client.fetch_tile(data_path, layer_id, quadkey)
    assert result == []

    client.close()


def test_tile_markers_parsed(httpx_mock):
    """200 response with markers returns list of dicts."""
    data_path = "cluster-data/{qkh}/uuid/data/path/gen"
    layer_id = "layer-uuid"
    quadkey = "031310"

    client = KubraClient()
    url = client.build_tile_url(data_path, layer_id, quadkey)
    httpx_mock.add_response(url=url, json=MOCK_TILE_RESPONSE, status_code=200)

    result = client.fetch_tile(data_path, layer_id, quadkey)
    assert len(result) == 2
    assert result[0]["id"] == "marker-1"

    client.close()


def test_fetch_all_tiles_partial_failure(httpx_mock):
    """Some tiles fail, others succeed; results from successful tiles are returned."""
    data_path = "cluster-data/{qkh}/uuid/data/path/gen"
    layer_id = "layer-uuid"
    quadkeys = ["031310", "031311", "031312"]

    client = KubraClient(throttle_min_ms=0, throttle_max_ms=0)

    url0 = client.build_tile_url(data_path, layer_id, quadkeys[0])
    url1 = client.build_tile_url(data_path, layer_id, quadkeys[1])
    url2 = client.build_tile_url(data_path, layer_id, quadkeys[2])

    httpx_mock.add_response(url=url0, json=MOCK_TILE_RESPONSE, status_code=200)
    httpx_mock.add_response(url=url1, status_code=500)
    httpx_mock.add_response(url=url2, json=MOCK_TILE_RESPONSE, status_code=200)

    results = client.fetch_all_tiles(data_path, layer_id, quadkeys)

    # Two tiles succeeded, each with 2 markers
    assert len(results) == 4

    client.close()


def test_ottawa_quadkeys():
    """mercantile produces reasonable number of quadkeys at zoom 8."""
    client = KubraClient()
    quadkeys = client.get_ottawa_quadkeys(zoom=8)

    # Ottawa bounding box at zoom 8 produces 2 tiles in practice
    assert 1 <= len(quadkeys) <= 16
    assert all(isinstance(qk, str) for qk in quadkeys)

    client.close()


def test_ottawa_quadkeys_default_zoom():
    """Default zoom=11 produces ~50 tiles for individual marker resolution."""
    client = KubraClient()
    quadkeys = client.get_ottawa_quadkeys()

    # Zoom 11 covers Ottawa with enough granularity for individual markers
    assert 20 <= len(quadkeys) <= 100
    assert all(isinstance(qk, str) for qk in quadkeys)

    client.close()
