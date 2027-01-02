"""Vacuum entity with clean-by-area support (vacuum.clean_area)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.vacuum import (
    Segment,
    StateVacuumEntity,
    VacuumActivity,
    VacuumEntityFeature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import TuyaRoomVacuumConfigEntry
from .const import (
    DP_COMMAND,
    DP_LOCATE,
    DP_PAUSE,
    DP_STATUS,
    DP_SUCTION,
    DP_SWITCH_CHARGE,
    DP_SWITCH_GO,
    STATUS_DOCKED,
    STATUS_ERROR,
    STATUS_IDLE,
    STATUS_PAUSED,
    STATUS_RETURNING,
    SUCTION_LEVELS,
)
from .entity import TuyaRoomVacuumEntity
from .protocol import build_room_clean


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TuyaRoomVacuumConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([TuyaRoomVacuum(entry)])


# More detail than Home Assistant's vacuum states offer, for cards that read a `status`
# attribute (vacuum-card). The words are the ones that card translates.
CLEANING_DETAIL = {
    "selectroom": "segment_cleaning",
    "zone": "zoned_cleaning",
    "areaing": "zoned_cleaning",
    "pose": "spot",
}
CHARGING = {"chargring", "charging"}


def segment_id(map_id: int, room: int) -> str:
    return f"{map_id}_{room}"


def parse_segment_id(value: str) -> int:
    """Accept '1234567890_4' or '4'."""
    return int(str(value).rsplit("_", 1)[-1])


class TuyaRoomVacuum(TuyaRoomVacuumEntity, StateVacuumEntity):
    """Tuya robot vacuum with room cleaning."""

    _attr_name = None
    _attr_supported_features = (
        VacuumEntityFeature.STATE
        | VacuumEntityFeature.START
        | VacuumEntityFeature.STOP
        | VacuumEntityFeature.PAUSE
        | VacuumEntityFeature.RETURN_HOME
        | VacuumEntityFeature.SEND_COMMAND
        | VacuumEntityFeature.CLEAN_AREA
        | VacuumEntityFeature.FAN_SPEED
        | VacuumEntityFeature.LOCATE
    )
    _attr_fan_speed_list = SUCTION_LEVELS

    def __init__(self, entry: TuyaRoomVacuumConfigEntry) -> None:
        super().__init__(entry)
        self._attr_unique_id = f"{entry.unique_id}_vacuum"
        self._issue_for: frozenset[str] | None = None

    # ---- state ---------------------------------------------------------

    @property
    def activity(self) -> VacuumActivity | None:
        status = self.client.get(DP_STATUS)
        if status is None:
            return None
        if status in STATUS_DOCKED:
            return VacuumActivity.DOCKED
        if status in STATUS_RETURNING:
            return VacuumActivity.RETURNING
        if status in STATUS_ERROR:
            return VacuumActivity.ERROR
        if status in STATUS_PAUSED or self.client.get(DP_PAUSE) is True:
            return VacuumActivity.PAUSED
        if status in STATUS_IDLE:
            return VacuumActivity.IDLE
        if self.client.get(DP_SWITCH_GO):
            return VacuumActivity.CLEANING
        return VacuumActivity.IDLE

    @property
    def fan_speed(self) -> str | None:
        return self.client.get(DP_SUCTION)

    @property
    def _card_status(self) -> str | None:
        activity = self.activity
        if activity is None:
            return None
        raw = self.client.get(DP_STATUS)
        if raw in CHARGING:
            return "charging"
        if activity is VacuumActivity.CLEANING:
            return CLEANING_DETAIL.get(raw, activity.value)
        return activity.value

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "status": self._card_status,
            "raw_status": self.client.get(DP_STATUS),
            "map_id": self.map_id,
            "position": self.client.path.position,
            "last_segments": self.client.last_segments,
        }

    # ---- commands -------------------------------------------------------

    async def async_start(self) -> None:
        self._send({DP_SWITCH_GO: True})

    async def async_stop(self, **kwargs: Any) -> None:
        self._send({DP_SWITCH_GO: False})

    async def async_pause(self) -> None:
        self._send({DP_PAUSE: True})

    async def async_return_to_base(self, **kwargs: Any) -> None:
        self._send({DP_SWITCH_CHARGE: True})

    async def async_locate(self, **kwargs: Any) -> None:
        self._send({DP_LOCATE: True})

    async def async_set_fan_speed(self, fan_speed: str, **kwargs: Any) -> None:
        if fan_speed not in SUCTION_LEVELS:
            raise HomeAssistantError(f"Unknown suction level: {fan_speed}")
        self._send({DP_SUCTION: fan_speed})

    async def async_send_command(
        self, command: str, params: dict[str, Any] | list[Any] | None = None, **kwargs: Any
    ) -> None:
        """Extra commands:
        - set_dp: {"dp": 109, "value": "strong"}
        - clean_rooms: {"rooms": [2, 6]}  (robot room IDs, bypassing areas)
        """
        params = params or {}
        if command == "set_dp" and isinstance(params, dict):
            self._send({int(params["dp"]): params["value"]})
        elif command == "clean_rooms" and isinstance(params, dict):
            await self._clean_rooms([int(r) for r in params["rooms"]])
        else:
            raise HomeAssistantError(f"Unknown command: {command}")

    # ---- clean by area ---------------------------------------------

    async def async_get_segments(self) -> list[Segment]:
        map_id = self.map_id
        if map_id is None:
            return []
        return [
            Segment(id=segment_id(map_id, room), name=name)
            for room, name in self.segment_names().items()
        ]

    async def async_clean_segments(self, segment_ids: list[str], **kwargs: Any) -> None:
        await self._clean_rooms([parse_segment_id(s) for s in segment_ids])

    async def _clean_rooms(self, rooms: list[int]) -> None:
        if not rooms:
            raise HomeAssistantError("No room selected")
        map_id = self.map_id
        if map_id is None:
            raise HomeAssistantError(
                "Unknown mapId: add the Tuya cloud credentials in the integration options "
                "or start a room clean from the vendor app once"
            )
        self._send({DP_COMMAND: build_room_clean(map_id, rooms)})

    # ---- map change detection --------------------------------

    @callback
    def _handle_update(self) -> None:
        super()._handle_update()
        if not self.available or self.map_id is None or self.registry_entry is None:
            return
        last_seen = self.last_seen_segments
        if last_seen is None:
            return
        current = frozenset(segment_id(self.map_id, r) for r in self.segment_names())
        if not current:
            return  # no names and no map yet: avoid false alarms
        if current != {s.id for s in last_seen}:
            if current != self._issue_for:
                self._issue_for = current
                self.async_create_segments_issue()
        else:
            self._issue_for = None
