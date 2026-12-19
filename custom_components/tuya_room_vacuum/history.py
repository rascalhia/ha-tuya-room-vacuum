"""Work out which rooms a finished cleaning task covered. No Home Assistant dependency.

Rules:
- A task starts when the status (DP105) becomes a cleaning status.
- It only counts if it finishes normally: the robot sends the "cleaning finished"
  event (DP128 = 6). A task that ends in the dock without that event (stopped,
  sent home, error) is discarded.
- Rooms: if the task was started with a room-clean command (DP127, echoed by the
  robot), those rooms. Otherwise, with a map, the rooms whose floor the path covered
  (the robot footprint must cover at least COVERAGE_THRESHOLD of the room, so just
  driving through a corridor does not count). Without command or map: nothing.
"""

from __future__ import annotations

from collections.abc import Sequence

from .const import (
    STATUS_DOCKED,
    STATUS_ERROR,
    STATUS_IDLE,
    STATUS_PAUSED,
    STATUS_RETURNING,
)
from .vacuum_map import MapLayout

EVENT_FINISHED = "6"
COMMAND_WINDOW = 180.0  # seconds between the room command and the start of cleaning
COVERAGE_THRESHOLD = 0.5
FOOTPRINT_RADIUS_MM = 150  # robot radius used to mark covered floor

NOT_CLEANING = STATUS_DOCKED | STATUS_RETURNING | STATUS_IDLE | STATUS_PAUSED | STATUS_ERROR


class CleaningTracker:
    """Feed it the robot state on every update; it returns the rooms of finished tasks."""

    def __init__(self) -> None:
        self.active = False
        self.command_rooms: list[int] | None = None
        self.covered: set[int] = set()  # grid cell indexes
        self._path_id: int | None = None
        self._path_index = 0
        self._event_seq: int | None = None
        self._command_time_seen: float | None = None

    def update(
        self,
        *,
        now: float,
        status: str | None,
        command_rooms: list[int] | None,
        command_time: float | None,
        path_id: int | None,
        points: Sequence[Sequence[int]],
        event_seq: int,
        event: str | None,
        layout: MapLayout | None,
    ) -> list[int] | None:
        finished: list[int] | None = None
        new_event = self._event_seq is not None and event_seq != self._event_seq
        self._event_seq = event_seq

        cleaning = status is not None and status not in NOT_CLEANING
        if cleaning and not self.active:
            self.active = True
            self.covered = set()
            self._path_id = path_id
            self._path_index = 0
            recent = command_time is not None and now - command_time <= COMMAND_WINDOW
            self.command_rooms = list(command_rooms) if recent and command_rooms else None
            self._command_time_seen = command_time

        if not self.active:
            return None

        # A room command sent while the task is running replaces the rooms.
        if command_time is not None and command_time != self._command_time_seen:
            self._command_time_seen = command_time
            self.command_rooms = list(command_rooms) if command_rooms else None

        if path_id != self._path_id:
            self._path_id = path_id
            self._path_index = 0
        if self._path_index > len(points):
            self._path_index = 0
        if layout is not None:
            self._mark(layout, points[self._path_index :])
        self._path_index = len(points)

        if new_event and event == EVENT_FINISHED:
            finished = self.rooms(layout)
            self.active = False
        elif status in STATUS_DOCKED:
            self.active = False  # back in the dock without the "finished" event
        return finished

    def rooms(self, layout: MapLayout | None) -> list[int]:
        if self.command_rooms:
            return sorted(set(self.command_rooms))
        if layout is None or not self.covered:
            return []
        counts: dict[int, int] = {}
        for idx in self.covered:
            room = layout.room_at_cell(idx % layout.width, idx // layout.width)
            if room is not None:
                counts[room] = counts.get(room, 0) + 1
        return sorted(
            room
            for room, n in counts.items()
            if layout.room_sizes.get(room) and n / layout.room_sizes[room] >= COVERAGE_THRESHOLD
        )

    def _mark(self, layout: MapLayout, points: Sequence[Sequence[int]]) -> None:
        radius = max(1, round(FOOTPRINT_RADIUS_MM / 1000 / layout.resolution))
        offsets = [
            (dx, dy)
            for dx in range(-radius, radius + 1)
            for dy in range(-radius, radius + 1)
            if dx * dx + dy * dy <= radius * radius
        ]
        w, h = layout.width, layout.height
        for point in points:
            cell = layout.grid_cell(point[0], point[1])
            if cell is None:
                continue
            col, row = cell
            for dx, dy in offsets:
                c, r = col + dx, row + dy
                if 0 <= c < w and 0 <= r < h:
                    self.covered.add(r * w + c)
