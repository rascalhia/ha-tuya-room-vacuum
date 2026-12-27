"""Diagnostics: what is needed to support another robot, without secrets or the home map."""

from __future__ import annotations

import re
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from . import TuyaRoomVacuumConfigEntry
from .const import (
    CONF_CLOUD_KEY,
    CONF_CLOUD_SECRET,
    CONF_DEVICE_ID,
    CONF_LOCAL_KEY,
    CONF_MAP_ID,
    CONF_SEGMENT_NAMES,
    DOMAIN,
    DP_COMMAND,
    DP_PATH,
)
from .entity import parse_segment_names
from .protocol import decode_json_dp

TO_REDACT = {
    CONF_LOCAL_KEY,
    CONF_CLOUD_KEY,
    CONF_CLOUD_SECRET,
    CONF_HOST,
    CONF_DEVICE_ID,
    CONF_MAP_ID,
    "mapId",
    "userId",
}
# Longer text may be a serial number or another identifier (DPs 130 and 131 on the
# KaBuM! Smart 900). Words made only of letters, such as status values, are kept.
MAX_TEXT_LEN = 11


def _dp_value(key: str, value: Any) -> Any:
    """Raw DPs can be long (paths, commands): keep their shape, not their content."""
    if key in (str(DP_PATH), str(DP_COMMAND)):
        decoded = decode_json_dp(value)
        if decoded is not None:
            return {"json_keys": sorted(decoded), "info_type": decoded.get("infoType")}
    if isinstance(value, str) and len(value) > MAX_TEXT_LEN and not value.isalpha():
        return f"<{len(value)} chars>"
    return value


def _options(options: dict[str, Any]) -> dict[str, Any]:
    """Options without secrets; of the room names, only the IDs."""
    names = parse_segment_names(options.get(CONF_SEGMENT_NAMES))
    return {**async_redact_data(options, TO_REDACT), CONF_SEGMENT_NAMES: sorted(names)}


def _cloud_error(error: str | None) -> str | None:
    """Kind of error and Tuya code only: the text may hold a link to the map."""
    if error is None:
        return None
    kind = error.split(":", 1)[0]
    code = re.search(r"'code': (\d+)", error)
    return f"{kind} (code {code[1]})" if code else kind


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: TuyaRoomVacuumConfigEntry
) -> dict[str, Any]:
    runtime = entry.runtime_data
    client = runtime.client
    layout = runtime.map.layout
    integration = await async_get_integration(hass, DOMAIN)

    return {
        "integration_version": str(integration.version),
        "entry": {
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": _options(dict(entry.options)),
        },
        "device": {
            "available": client.available,
            "status_refused": client.status_refused,
            "dps": {key: _dp_value(key, value) for key, value in sorted(client.dps.items())},
            "last_command": async_redact_data(client.last_command, TO_REDACT)
            if client.last_command
            else None,
            "last_segments": client.last_segments,
            "last_event": client.last_event,
            "path_points": len(client.path.points),
        },
        "map": None
        if layout is None
        else {
            # Metadata only: the bitmap is a floor plan of the user's home.
            "map_id_matches": layout.map_id == entry.data.get(CONF_MAP_ID),
            "width": layout.width,
            "height": layout.height,
            "resolution": layout.resolution,
            "rooms": sorted(layout.rooms),
            "room_sizes": layout.room_sizes,
            "no_go_zones": len(layout.zones),
            "has_dock": layout.dock is not None,
        },
        "map_cloud": {
            "configured": runtime.map.cloud_configured,
            "last_error": _cloud_error(runtime.map.last_error),
        },
        "history": {str(room): ts.isoformat() for room, ts in runtime.history.last_cleaned.items()},
    }
