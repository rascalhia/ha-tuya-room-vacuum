"""Map camera: cloud layout + live position/path from the local DP123."""

from __future__ import annotations

from typing import Any

from homeassistant.components.camera import Camera
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import TuyaRoomVacuumConfigEntry
from .const import DP_STATUS, STATUS_DOCKED
from .entity import TuyaRoomVacuumEntity
from .vacuum_map import render_base, render_png

SCALE = 4


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TuyaRoomVacuumConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([TuyaVacuumMapCamera(entry)])


class TuyaVacuumMapCamera(TuyaRoomVacuumEntity, Camera):
    """Renders the vacuum map as a PNG."""

    _attr_translation_key = "map"

    def __init__(self, entry: TuyaRoomVacuumConfigEntry) -> None:
        Camera.__init__(self)
        TuyaRoomVacuumEntity.__init__(self, entry)
        self.content_type = "image/png"
        self._attr_unique_id = f"{entry.unique_id}_map"
        self._base: Any = None
        self._base_key: Any = None
        self._png: bytes | None = None
        self._png_key: Any = None

    @property
    def available(self) -> bool:
        return self.map_manager.layout is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        layout = self.map_manager.layout
        return {
            "map_id": layout.map_id if layout else None,
            "rooms": sorted(layout.rooms) if layout else [],
            "last_error": self.map_manager.last_error,
        }

    def camera_image(self, width: int | None = None, height: int | None = None) -> bytes | None:
        """Render (runs in the executor)."""
        manager = self.map_manager
        layout = manager.layout
        if layout is None:
            return None
        names = self.segment_names()
        base_key = (manager.version, tuple(sorted(names.items())))
        if base_key != self._base_key:
            self._base = render_base(layout, names, SCALE)
            self._base_key = base_key
            self._png_key = None

        tracker = self.client.path
        live = list(tracker.points)
        path = live or manager.cloud_path
        if self.client.get(DP_STATUS) in STATUS_DOCKED and layout.dock:
            position = list(layout.dock)
        else:
            position = tracker.position if live else (path[-1] if path else None)
        key = (base_key, tracker.path_id, len(path), tuple(position) if position else None)
        if key != self._png_key or self._png is None:
            self._png = render_png(self._base, layout, path, position, SCALE)
            self._png_key = key
        return self._png
