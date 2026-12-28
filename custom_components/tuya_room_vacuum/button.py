"""Buttons: one per room (cleans just that room) and "refresh map"."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import TuyaRoomVacuumConfigEntry
from .client import DeviceError
from .cloud import CloudError
from .const import DP_COMMAND
from .entity import TuyaRoomVacuumEntity, known_rooms
from .protocol import build_room_clean
from .vacuum_map import MapError


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TuyaRoomVacuumConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    # Rooms come from the configured names plus the cached map (DP114 may not have arrived yet).
    entities: list[ButtonEntity] = [
        RoomCleanButton(entry, room, name) for room, name in known_rooms(entry).items()
    ]
    if entry.runtime_data.map.cloud_configured:
        entities.append(RefreshMapButton(entry))
    async_add_entities(entities)


class RoomCleanButton(TuyaRoomVacuumEntity, ButtonEntity):
    _attr_translation_key = "clean_room"

    def __init__(self, entry: TuyaRoomVacuumConfigEntry, room: int, name: str) -> None:
        super().__init__(entry)
        self._room = room
        self._attr_translation_placeholders = {"room": name}
        self._attr_unique_id = f"{entry.unique_id}_clean_room_{room}"

    async def async_press(self) -> None:
        if self.map_id is None:
            raise HomeAssistantError(
                "Unknown mapId: add the Tuya cloud credentials in the integration options "
                "or start a room clean from the vendor app once"
            )
        try:
            self.client.send({DP_COMMAND: build_room_clean(self.map_id, [self._room])})
        except DeviceError as err:
            raise HomeAssistantError(f"Vacuum unavailable: {err}") from err


class RefreshMapButton(TuyaRoomVacuumEntity, ButtonEntity):
    _attr_translation_key = "refresh_map"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, entry: TuyaRoomVacuumConfigEntry) -> None:
        super().__init__(entry)
        self._attr_unique_id = f"{entry.unique_id}_refresh_map"

    @property
    def available(self) -> bool:
        return True

    async def async_press(self) -> None:
        try:
            await self.map_manager.async_refresh()
        except (CloudError, MapError) as err:
            raise HomeAssistantError(f"Could not download the map: {err}") from err
