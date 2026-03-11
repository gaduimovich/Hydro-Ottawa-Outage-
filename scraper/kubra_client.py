"""
Kubra HTTP client module.

Executes the full discovery chain:
  bootstrap -> currentState -> configuration -> tile fetch

SSL scoping:
  - bootstrap_client: verify=False (outages.hydroottawa.com has cert issues)
  - kubra_client: verify=True (default, for all kubra.io requests)
"""
import re
import time
import random
import logging
import urllib3

import httpx
import mercantile

logger = logging.getLogger(__name__)

# Ottawa bounding box (west, south, east, north)
OTTAWA_BBOX = (-76.4, 45.1, -75.0, 45.7)


class BootstrapError(Exception):
    """Raised when instanceId/viewId cannot be extracted from the bootstrap page."""


def fetch_with_retry(
    client: httpx.Client,
    url: str,
    max_attempts: int = 3,
    base_delay: float = 1.0,
) -> httpx.Response:
    """GET url with exponential-backoff retry (1s, 2s, 4s by default)."""
    for attempt in range(max_attempts):
        try:
            resp = client.get(url)
            resp.raise_for_status()
            return resp
        except httpx.HTTPStatusError as exc:
            if attempt == max_attempts - 1:
                raise
            delay = base_delay * (2 ** attempt)
            logger.warning(
                "Request to %s failed (attempt %d/%d): %s — retrying in %.1fs",
                url,
                attempt + 1,
                max_attempts,
                exc,
                delay,
            )
            if delay > 0:
                time.sleep(delay)
        except httpx.HTTPError as exc:
            if attempt == max_attempts - 1:
                raise
            delay = base_delay * (2 ** attempt)
            logger.warning(
                "HTTP error for %s (attempt %d/%d): %s — retrying in %.1fs",
                url,
                attempt + 1,
                max_attempts,
                exc,
                delay,
            )
            if delay > 0:
                time.sleep(delay)
    # Should never reach here; loop always raises or returns
    raise RuntimeError("fetch_with_retry loop exhausted without result")


class KubraClient:
    """
    Kubra Storm Center HTTP client.

    Manages two separate httpx clients for SSL scoping:
      - bootstrap_client: verify=False for outages.hydroottawa.com
      - kubra_client:     verify=True (default) for all kubra.io requests

    Usage:
        client = KubraClient()
        instance_id, view_id = client.bootstrap()
        state = client.fetch_current_state(instance_id, view_id)
        config = client.fetch_configuration(instance_id, view_id, state["deployment_id"])
        quadkeys = client.get_ottawa_quadkeys()
        markers = client.fetch_all_tiles(state["generation_path"], config["report_uuids"][0], quadkeys)
        client.close()
    """

    def __init__(
        self,
        throttle_min_ms: int = 100,
        throttle_max_ms: int = 500,
        retry_base_delay: float = 1.0,
    ) -> None:
        # Suppress InsecureRequestWarning for the bootstrap client
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

        self.bootstrap_client = httpx.Client(verify=False, timeout=10.0)
        self.kubra_client = httpx.Client(timeout=15.0)

        self.throttle_min_ms = throttle_min_ms
        self.throttle_max_ms = throttle_max_ms
        self.retry_base_delay = retry_base_delay

    def bootstrap(self) -> tuple[str, str]:
        """
        Fetch instanceId and viewId from the Hydro Ottawa outages page.

        Raises BootstrapError if extraction fails — NEVER falls back to cached values.

        Returns:
            (instance_id, view_id)
        """
        try:
            resp = self.bootstrap_client.get("https://outages.hydroottawa.com")
        except httpx.HTTPError as exc:
            raise BootstrapError(
                f"Failed to fetch bootstrap page: {exc}"
            ) from exc

        if resp.status_code != 200:
            raise BootstrapError(
                f"Bootstrap page returned HTTP {resp.status_code}"
            )

        html = resp.text

        # Match both JS property (instanceId: 'GUID') and JSON ("instanceId": "GUID") formats
        guid = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
        instance_match = re.search(
            rf"""instanceId['"]*\s*:\s*['"]({guid})['"]""",
            html,
        )
        view_match = re.search(
            rf"""viewId['"]*\s*:\s*['"]({guid})['"]""",
            html,
        )

        if not instance_match or not view_match:
            raise BootstrapError(
                "Failed to extract instanceId/viewId from bootstrap page"
            )

        instance_id = instance_match.group(1)
        view_id = view_match.group(1)
        logger.info("Bootstrap: instanceId=%s viewId=%s", instance_id, view_id)
        return instance_id, view_id

    def fetch_current_state(self, instance_id: str, view_id: str) -> dict:
        """
        Fetch currentState for the given Kubra instance/view.

        Returns dict with keys: deployment_id, generation_path, updated_at
        """
        url = (
            f"https://kubra.io/stormcenter/api/v1/stormcenters/"
            f"{instance_id}/views/{view_id}/currentState?preview=false"
        )
        resp = fetch_with_retry(
            self.kubra_client,
            url,
            max_attempts=3,
            base_delay=self.retry_base_delay,
        )
        data = resp.json()
        return {
            "deployment_id": data["stormcenterDeploymentId"],
            "generation_path": data["data"]["interval_generation_data"],
            "cluster_generation_template": data["data"].get("cluster_interval_generation_data"),
            "updated_at": data.get("updatedAt"),
        }

    def fetch_configuration(
        self, instance_id: str, view_id: str, deployment_id: str
    ) -> dict:
        """
        Fetch deployment configuration to extract report UUIDs.

        Returns dict with key: report_uuids (list of str)
        """
        url = (
            f"https://kubra.io/stormcenter/api/v1/stormcenters/"
            f"{instance_id}/views/{view_id}/configuration/{deployment_id}?preview=false"
        )
        resp = fetch_with_retry(
            self.kubra_client,
            url,
            max_attempts=3,
            base_delay=self.retry_base_delay,
        )
        data = resp.json()

        # Extract layer IDs from config.layers.data.interval_generation_data
        report_uuids: list[str] = []
        config = data.get("config", data)
        interval_data = (
            config.get("layers", {})
            .get("data", {})
            .get("interval_generation_data", [])
        )
        for layer in interval_data:
            layer_id = layer.get("id")
            # Only include cluster layers (outage data), skip thematic layers
            if layer_id and layer.get("type", "").startswith("CLUSTER"):
                report_uuids.append(layer_id)

        return {"report_uuids": report_uuids}

    def get_ottawa_quadkeys(self, zoom: int = 11) -> list[str]:
        """
        Return quadkeys covering the Ottawa service area at the given zoom level.

        Uses Ottawa bounding box (-76.4, 45.1, -75.0, 45.7).
        Zoom 11 produces ~50 tiles — enough to get individual markers
        instead of cluster/aggregate data returned at lower zoom levels.
        """
        tiles = list(mercantile.tiles(*OTTAWA_BBOX, zooms=zoom))
        return [mercantile.quadkey(t) for t in tiles]

    def build_tile_url(self, data_path: str, layer_id: str, quadkey: str) -> str:
        """
        Construct tile URL using the cluster generation template.

        data_path is the cluster_generation_template containing a {qkh} placeholder.
        qkh = quadkey[-3:][::-1]  — last 3 chars of quadkey, reversed.
        """
        qkh = quadkey[-3:][::-1]
        base = data_path.replace("{qkh}", qkh)
        return f"https://kubra.io/{base}/public/{layer_id}/{quadkey}.json"

    def fetch_tile(self, data_path: str, layer_id: str, quadkey: str) -> list[dict]:
        """
        Fetch a single cluster tile.

        Returns:
            List of marker dicts. Empty list on 404 (no outages in tile).

        Raises:
            httpx.HTTPStatusError for non-404 HTTP errors.
        """
        url = self.build_tile_url(data_path, layer_id, quadkey)
        resp = self.kubra_client.get(url)

        if resp.status_code == 404:
            return []

        resp.raise_for_status()
        data = resp.json()
        # Kubra V3 tile JSON: {"file_data": [...]} (list of marker dicts)
        file_data = data.get("file_data", [])
        if isinstance(file_data, list):
            return file_data
        # Legacy fallback: {"file_data": {"markers": [...]}}
        return file_data.get("markers", [])

    def fetch_all_tiles(
        self, data_path: str, layer_id: str, quadkeys: list[str]
    ) -> list[dict]:
        """
        Fetch markers from all quadkey tiles.

        Throttles between requests. On per-tile exception, logs and continues.
        Returns all successfully fetched markers. Logs warning summary for failures.
        """
        results: list[dict] = []
        failed_tiles: list[tuple[str, str]] = []

        for quadkey in quadkeys:
            try:
                markers = self.fetch_tile(data_path, layer_id, quadkey)
                results.extend(markers)
            except Exception as exc:
                failed_tiles.append((quadkey, str(exc)))

            if self.throttle_max_ms > 0:
                delay_ms = random.randint(self.throttle_min_ms, self.throttle_max_ms)
                time.sleep(delay_ms / 1000)

        if failed_tiles:
            logger.warning(
                "%d tile(s) failed: %s",
                len(failed_tiles),
                [qk for qk, _ in failed_tiles],
            )

        return results

    def close(self) -> None:
        """Close both HTTP clients."""
        self.bootstrap_client.close()
        self.kubra_client.close()
