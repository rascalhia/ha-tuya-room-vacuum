"""Binary sensor: mop attached."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import TuyaRoomVacuumConfigEntry
from .const import DP_MOP_INSTALLED
from .entity import TuyaRoomVacuumEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TuyaRoomVacuumConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([MopInstalledSensor(entry)])


class MopInstalledSensor(TuyaRoomVacuumEntity, BinarySensorEntity):
    _attr_translation_key = "mop_installed"

    def __init__(self, entry: TuyaRoomVacuumConfigEntry) -> None:
        super().__init__(entry)
        self._attr_unique_id = f"{entry.unique_id}_mop_installed"

    @property
    def is_on(self) -> bool | None:
        return self.client.get(DP_MOP_INSTALLED)
