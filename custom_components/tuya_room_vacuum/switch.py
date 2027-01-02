"""Switch: mop without vacuuming."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import TuyaRoomVacuumConfigEntry
from .const import DP_MOP_INSTALLED, DP_ONLY_MOP
from .entity import TuyaRoomVacuumEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TuyaRoomVacuumConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([OnlyMopSwitch(entry)])


class OnlyMopSwitch(TuyaRoomVacuumEntity, SwitchEntity):
    """Applies to whole-home and room cleaning. The robot only accepts it with the mop attached."""

    _attr_translation_key = "only_mop"

    def __init__(self, entry: TuyaRoomVacuumConfigEntry) -> None:
        super().__init__(entry)
        self._attr_unique_id = f"{entry.unique_id}_only_mop"

    @property
    def available(self) -> bool:
        return super().available and self.client.get(DP_MOP_INSTALLED) is True

    @property
    def is_on(self) -> bool | None:
        return self.client.get(DP_ONLY_MOP)

    async def async_turn_on(self, **kwargs: Any) -> None:
        self._send({DP_ONLY_MOP: True})

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._send({DP_ONLY_MOP: False})
