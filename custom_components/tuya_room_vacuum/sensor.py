"""Sensors."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
import math
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfArea, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import TuyaRoomVacuumConfigEntry
from .client import TuyaVacuumClient
from .const import (
    CONSUMABLES,
    DP_BATTERY,
    DP_CLEAN_AREA,
    DP_CLEAN_TIME,
    DP_EVENT,
    DP_FAULT,
    DP_STATUS,
    DP_SUCTION,
    DP_TOTAL_AREA,
    DP_TOTAL_COUNT,
    DP_TOTAL_TIME,
    DP_WATER_LEVEL,
    STATUS_OPTIONS,
)
from .entity import TuyaRoomVacuumEntity, known_rooms


@dataclass(frozen=True, kw_only=True)
class TuyaVacuumSensorDescription(SensorEntityDescription):
    value_fn: Callable[[TuyaVacuumClient], Any]
    attrs_fn: Callable[[TuyaVacuumClient], dict[str, Any]] | None = None


def _dp(dp: int) -> Callable[[TuyaVacuumClient], Any]:
    return lambda c: c.get(dp)


def _clean_minutes(c: TuyaVacuumClient) -> int | None:
    """Whole minutes: cards and templates read the raw state."""
    value = c.get(DP_CLEAN_TIME)
    return int(value // 60) if isinstance(value, (int, float)) else None


def _total_hours(c: TuyaVacuumClient) -> float | None:
    value = c.get(DP_TOTAL_TIME)
    return round(value / 3600, 1) if isinstance(value, (int, float)) else None


def _status(c: TuyaVacuumClient) -> str | None:
    raw = c.get(DP_STATUS)
    return raw if raw in STATUS_OPTIONS else None


def _remaining_hours(used_s: Any, life_h: int) -> int | None:
    if not isinstance(used_s, (int, float)):
        return None
    return max(0, math.floor(life_h - used_s / 3600))


def _remaining_pct(used_s: Any, life_h: int) -> int | None:
    if not isinstance(used_s, (int, float)):
        return None
    return max(0, math.floor((life_h - used_s / 3600) / life_h * 100))


SENSORS: tuple[TuyaVacuumSensorDescription, ...] = (
    TuyaVacuumSensorDescription(
        key="battery",
        device_class=SensorDeviceClass.BATTERY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_dp(DP_BATTERY),
    ),
    TuyaVacuumSensorDescription(
        key="status",
        translation_key="status",
        device_class=SensorDeviceClass.ENUM,
        options=STATUS_OPTIONS,
        value_fn=_status,
        attrs_fn=lambda c: {"raw": c.get(DP_STATUS)},
    ),
    TuyaVacuumSensorDescription(
        key="clean_time",
        translation_key="clean_time",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_display_precision=0,
        value_fn=_clean_minutes,
    ),
    TuyaVacuumSensorDescription(
        key="clean_area",
        translation_key="clean_area",
        device_class=SensorDeviceClass.AREA,
        native_unit_of_measurement=UnitOfArea.SQUARE_METERS,
        suggested_display_precision=0,
        value_fn=_dp(DP_CLEAN_AREA),
    ),
    TuyaVacuumSensorDescription(
        key="suction",
        translation_key="suction",
        value_fn=_dp(DP_SUCTION),
    ),
    TuyaVacuumSensorDescription(
        key="water_level",
        translation_key="water_level",
        value_fn=_dp(DP_WATER_LEVEL),
    ),
    TuyaVacuumSensorDescription(
        key="total_area",
        translation_key="total_area",
        device_class=SensorDeviceClass.AREA,
        native_unit_of_measurement=UnitOfArea.SQUARE_METERS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=0,
        value_fn=_dp(DP_TOTAL_AREA),
    ),
    TuyaVacuumSensorDescription(
        key="total_time",
        translation_key="total_time",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        suggested_display_precision=1,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=_total_hours,
    ),
    TuyaVacuumSensorDescription(
        key="total_count",
        translation_key="total_count",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=_dp(DP_TOTAL_COUNT),
    ),
    TuyaVacuumSensorDescription(
        key="fault",
        translation_key="fault",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_dp(DP_FAULT),
    ),
    TuyaVacuumSensorDescription(
        key="event",
        translation_key="event",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_dp(DP_EVENT),
    ),
    *(
        TuyaVacuumSensorDescription(
            key=key,
            translation_key=key,
            native_unit_of_measurement=PERCENTAGE,
            state_class=SensorStateClass.MEASUREMENT,
            value_fn=lambda c, dp=dp, life=life: _remaining_pct(c.get(dp), life),
            attrs_fn=lambda c, dp=dp, life=life: {
                "remaining_hours": _remaining_hours(c.get(dp), life),
                "lifetime_hours": life,
                "dp": dp,
            },
        )
        for key, dp, life in CONSUMABLES
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TuyaRoomVacuumConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    entities: list[SensorEntity] = [TuyaVacuumSensor(entry, desc) for desc in SENSORS]
    entities += [LastCleanedSensor(entry, room, name) for room, name in known_rooms(entry).items()]
    async_add_entities(entities)


class TuyaVacuumSensor(TuyaRoomVacuumEntity, SensorEntity):
    entity_description: TuyaVacuumSensorDescription

    def __init__(
        self, entry: TuyaRoomVacuumConfigEntry, description: TuyaVacuumSensorDescription
    ) -> None:
        super().__init__(entry)
        self.entity_description = description
        self._attr_unique_id = f"{entry.unique_id}_{description.key}"

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self.client)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        fn = self.entity_description.attrs_fn
        return fn(self.client) if fn else None


class LastCleanedSensor(TuyaRoomVacuumEntity, SensorEntity):
    """When a room was last cleaned by a task that finished normally."""

    _attr_translation_key = "last_cleaned"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, entry: TuyaRoomVacuumConfigEntry, room: int, name: str) -> None:
        super().__init__(entry)
        self._room = room
        self._attr_translation_placeholders = {"room": name}
        self._attr_unique_id = f"{entry.unique_id}_last_cleaned_{room}"

    @property
    def available(self) -> bool:
        return True  # history is stored locally, even with the robot offline

    @property
    def native_value(self) -> datetime | None:
        return self._entry.runtime_data.history.last_cleaned.get(self._room)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"room_id": self._room}
