"""Keeps the decoded map: cached on disk, refreshed from the (optional) Tuya cloud."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.storage import Store

from .cloud import CloudError, fetch_map_files
from .const import (
    CONF_CLOUD_KEY,
    CONF_CLOUD_REGION,
    CONF_CLOUD_SECRET,
    CONF_DEVICE_ID,
    DEFAULT_CLOUD_REGION,
    DOMAIN,
)
from .vacuum_map import MapError, MapLayout

_LOGGER = logging.getLogger(__name__)

STORE_VERSION = 1


def store_key(entry_id: str) -> str:
    return f"{DOMAIN}.{entry_id}.map"


def _path_points(doc: dict[str, Any] | None) -> list[list[int]]:
    body = (doc or {}).get("data") or {}
    pts = body.get("posArray") or []
    return [p for p in pts if isinstance(p, list) and len(p) == 2]


class MapManager:
    """Owns the current map layout."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, signal: str) -> None:
        self._hass = hass
        self._entry = entry
        self._signal = signal
        self._store: Store[dict[str, Any]] = Store(hass, STORE_VERSION, store_key(entry.entry_id))
        self._lock = asyncio.Lock()
        self._requested_map_id: int | None = None
        self.layout: MapLayout | None = None
        self.cloud_path: list[list[int]] = []
        self.version = 0
        self.last_error: str | None = None

    @property
    def cloud_configured(self) -> bool:
        opts = self._entry.options
        return bool(opts.get(CONF_CLOUD_KEY) and opts.get(CONF_CLOUD_SECRET))

    async def async_load(self) -> None:
        """Load the cached map from disk."""
        data = await self._store.async_load()
        if not data or "layout" not in data:
            return
        try:
            self.layout = await self._hass.async_add_executor_job(
                MapLayout.from_json, data["layout"]
            )
        except MapError as err:
            _LOGGER.warning("Cached map is invalid: %s", err)
            return
        self.cloud_path = _path_points(data.get("path"))
        self.version += 1

    async def async_refresh(self) -> None:
        """Download the map from the cloud. Raises CloudError/MapError."""
        if not self.cloud_configured:
            raise CloudError("cloud credentials not configured")
        opts = self._entry.options
        async with self._lock:
            try:
                layout_doc, path_doc = await self._hass.async_add_executor_job(
                    fetch_map_files,
                    opts.get(CONF_CLOUD_REGION, DEFAULT_CLOUD_REGION),
                    opts[CONF_CLOUD_KEY],
                    opts[CONF_CLOUD_SECRET],
                    self._entry.data[CONF_DEVICE_ID],
                )
                layout = await self._hass.async_add_executor_job(MapLayout.from_json, layout_doc)
            except (CloudError, MapError) as err:
                self.last_error = str(err)
                raise
            self.layout = layout
            self.cloud_path = _path_points(path_doc)
            self.version += 1
            self.last_error = None
            await self._store.async_save({"layout": layout_doc, "path": path_doc})
        _LOGGER.info("Map %s downloaded (%d rooms)", layout.map_id, len(layout.rooms))
        async_dispatcher_send(self._hass, self._signal)

    async def async_try_refresh(self) -> None:
        """Refresh, logging instead of raising."""
        try:
            await self.async_refresh()
        except (CloudError, MapError) as err:
            _LOGGER.warning("Could not download the map: %s", err)

    @callback
    def check_map_id(self, seen: int | None) -> None:
        """Re-download when the robot reports a map we don't have."""
        if (
            seen is None
            or not self.cloud_configured
            or (self.layout is not None and self.layout.map_id == seen)
            or seen == self._requested_map_id
        ):
            return
        self._requested_map_id = seen
        self._entry.async_create_background_task(
            self._hass, self.async_try_refresh(), "tuya_room_vacuum_map_refresh"
        )

    async def async_remove(self) -> None:
        await self._store.async_remove()
