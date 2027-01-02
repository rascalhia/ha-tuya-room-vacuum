"""Selects: suction and water level."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import TuyaRoomVacuumConfigEntry
from .const import DP_SUCTION, DP_WATER_LEVEL, SUCTION_LEVELS, WATER_LEVELS
from .entity import TuyaRoomVacuumEntity


@dataclass(frozen=True, kw_only=True)
class TuyaVacuumSelectDescription(SelectEntityDescription):
    dp: int


SELECTS = (
    TuyaVacuumSelectDescription(
        key="suction", translation_key="suction", dp=DP_SUCTION, options=SUCTION_LEVELS
    ),
    TuyaVacuumSelectDescription(
        key="water_level", translation_key="water_level", dp=DP_WATER_LEVEL, options=WATER_LEVELS
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TuyaRoomVacuumConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities(TuyaVacuumSelect(entry, desc) for desc in SELECTS)


class TuyaVacuumSelect(TuyaRoomVacuumEntity, SelectEntity):
    entity_description: TuyaVacuumSelectDescription

    def __init__(
        self, entry: TuyaRoomVacuumConfigEntry, description: TuyaVacuumSelectDescription
    ) -> None:
        super().__init__(entry)
        self.entity_description = description
        self._attr_unique_id = f"{entry.unique_id}_{description.key}"

    @property
    def current_option(self) -> str | None:
        value = self.client.get(self.entity_description.dp)
        return value if value in self.options else None

    async def async_select_option(self, option: str) -> None:
        self._send({self.entity_description.dp: option})
