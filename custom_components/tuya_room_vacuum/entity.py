"""Base entity."""

from __future__ import annotations

from typing import Any

from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity

from . import TuyaRoomVacuumConfigEntry, signal_update
from .client import DeviceError, TuyaVacuumClient
from .const import (
    CONF_DEVICE_ID,
    CONF_MAP_ID,
    CONF_MODEL,
    CONF_SEGMENT_NAMES,
    DOMAIN,
)
from .map_manager import MapManager


def parse_segment_names(text: str | None) -> dict[int, str]:
    """Parse '1=Kitchen\\n2=Living room' (or comma separated) into {1: 'Kitchen', ...}."""
    names: dict[int, str] = {}
    if not text:
        return names
    for part in text.replace(",", "\n").splitlines():
        if "=" not in part:
            continue
        key, _, name = part.partition("=")
        try:
            names[int(key.strip())] = name.strip()
        except ValueError:
            continue
    return names


def known_rooms(entry: TuyaRoomVacuumConfigEntry) -> dict[int, str]:
    """Rooms known at setup: configured names plus the rooms of the cached map."""
    names = parse_segment_names(entry.options.get(CONF_SEGMENT_NAMES))
    layout = entry.runtime_data.map.layout
    if layout is not None:
        for room in layout.rooms:
            names.setdefault(room, f"{room}")
    return dict(sorted(names.items()))


class TuyaRoomVacuumEntity(Entity):
    """Base entity: listens to the client and shares the device."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry: TuyaRoomVacuumConfigEntry) -> None:
        self._entry = entry
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.data[CONF_DEVICE_ID])},
            name=entry.title,
            manufacturer="Tuya",
            model=entry.options.get(CONF_MODEL) or None,
        )

    @property
    def client(self) -> TuyaVacuumClient:
        return self._entry.runtime_data.client

    @property
    def map_manager(self) -> MapManager:
        return self._entry.runtime_data.map

    @property
    def available(self) -> bool:
        return self.client.available

    @property
    def map_id(self) -> int | None:
        value = self._entry.data.get(CONF_MAP_ID)
        return int(value) if value not in (None, "") else None

    def segment_names(self) -> dict[int, str]:
        """Rooms from the options and the map, with the names from the options."""
        names = parse_segment_names(self._entry.options.get(CONF_SEGMENT_NAMES))
        ids = set(names)
        layout = self.map_manager.layout
        if layout is not None:
            ids |= set(layout.rooms)
        return {i: names.get(i, f"Room {i}") for i in sorted(ids)}

    def _send(self, dps: dict[int, Any]) -> None:
        try:
            self.client.send(dps)
        except DeviceError as err:
            raise HomeAssistantError(f"Vacuum unavailable: {err}") from err

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, signal_update(self._entry.entry_id), self._handle_update
            )
        )

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()
