"""Keeps the "last cleaned" timestamp of each room, persisted across restarts."""

from __future__ import annotations

from datetime import datetime
import logging
import time
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .client import TuyaVacuumClient
from .const import DOMAIN, DP_CLEAN_TIME, DP_STATUS
from .history import CleaningTracker
from .map_manager import MapManager

_LOGGER = logging.getLogger(__name__)

STORE_VERSION = 1
SAVE_DELAY = 10


def history_store_key(entry_id: str) -> str:
    return f"{DOMAIN}.{entry_id}.history"


class CleaningHistory:
    """Feeds the tracker from client updates and stores finished rooms."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, STORE_VERSION, history_store_key(entry_id))
        self.tracker = CleaningTracker()
        self.last_cleaned: dict[int, datetime] = {}

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        for room, value in (data.get("rooms") or {}).items():
            parsed = dt_util.parse_datetime(value)
            if parsed is not None:
                self.last_cleaned[int(room)] = parsed

    @callback
    def async_update(self, client: TuyaVacuumClient, map_manager: MapManager) -> bool:
        """Process the latest robot state. Returns True if a task finished."""
        rooms = self.tracker.update(
            now=time.monotonic(),
            status=client.get(DP_STATUS),
            command_rooms=client.last_segments,
            command_time=client.last_command_time,
            path_id=client.path.path_id,
            points=client.path.points,
            event_seq=client.event_seq,
            event=client.last_event,
            layout=map_manager.layout,
            clean_time=client.get(DP_CLEAN_TIME),
        )
        if not rooms:
            return False
        now = dt_util.utcnow()
        for room in rooms:
            self.last_cleaned[room] = now
        _LOGGER.debug("Cleaning finished, rooms %s", rooms)
        self._store.async_delay_save(self._data, SAVE_DELAY)
        return True

    @callback
    def _data(self) -> dict[str, Any]:
        return {"rooms": {str(room): ts.isoformat() for room, ts in self.last_cleaned.items()}}

    async def async_remove(self) -> None:
        await self._store.async_remove()
