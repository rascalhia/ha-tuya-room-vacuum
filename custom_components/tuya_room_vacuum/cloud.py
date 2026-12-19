"""Optional Tuya cloud access, used only to download the map files. Blocking."""

from __future__ import annotations

import json
import logging
from typing import Any

import requests
import tinytuya

_LOGGER = logging.getLogger(__name__)

MAP_ENDPOINT = "/v1.0/users/sweepers/file/{device_id}/realtime-map"
MAP_TYPE_LAYOUT = 0
MAP_TYPE_PATH = 1


class CloudError(Exception):
    """Cloud request failed."""


def fetch_map_files(
    region: str, key: str, secret: str, device_id: str
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Return (layout, path) JSON documents for the device."""
    try:
        cloud = tinytuya.Cloud(
            apiRegion=region, apiKey=key, apiSecret=secret, apiDeviceID=device_id
        )
    except TypeError as err:
        raise CloudError("missing credentials") from err
    if cloud.error:
        raise CloudError(f"authentication failed: {cloud.error}")

    result = cloud.cloudrequest(MAP_ENDPOINT.format(device_id=device_id))
    if not isinstance(result, dict) or not result.get("success"):
        raise CloudError(f"map request failed: {result}")

    layout: dict[str, Any] | None = None
    path: dict[str, Any] | None = None
    for item in result.get("result") or []:
        url = item.get("map_url")
        if not url:
            continue
        try:
            resp = requests.get(url, timeout=30)
            resp.raise_for_status()
            doc = json.loads(resp.content)
        except (requests.RequestException, ValueError) as err:
            raise CloudError(f"download failed: {err}") from err
        if item.get("map_type") == MAP_TYPE_LAYOUT:
            layout = doc
        elif item.get("map_type") == MAP_TYPE_PATH:
            path = doc
    if layout is None:
        raise CloudError("no layout in the cloud response (unsupported map format?)")
    return layout, path
