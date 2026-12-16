"""One button per room: cleans just that room (handy for testing and dashboards)."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import TuyaRoomVacuumConfigEntry
from .client import DeviceError
from .const import CONF_SEGMENT_NAMES, DP_COMMAND
from .entity import TuyaRoomVacuumEntity, parse_segment_names
from .protocol import build_room_clean


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TuyaRoomVacuumConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    # Buttons come from the configured room names (DP114 may not have arrived yet).
    names = parse_segment_names(entry.options.get(CONF_SEGMENT_NAMES))
    async_add_entities(
        RoomCleanButton(entry, room, name) for room, name in sorted(names.items())
    )


class RoomCleanButton(TuyaRoomVacuumEntity, ButtonEntity):
    _attr_translation_key = "clean_room"

    def __init__(self, entry: TuyaRoomVacuumConfigEntry, room: int, name: str) -> None:
        super().__init__(entry)
        self._room = room
        self._attr_translation_placeholders = {"room": name}
        self._attr_unique_id = f"{entry.unique_id}_clean_room_{room}"

    async def async_press(self) -> None:
        if self.map_id is None:
            raise HomeAssistantError("Unknown mapId")
        try:
            self.client.send({DP_COMMAND: build_room_clean(self.map_id, [self._room])})
        except DeviceError as err:
            raise HomeAssistantError(f"Vacuum unavailable: {err}") from err
