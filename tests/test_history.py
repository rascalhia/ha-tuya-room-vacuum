"""Tests for the "last cleaned" room tracker, using a synthetic map."""

import base64

import lz4.block
from trv import history
from trv.vacuum_map import MapLayout

W, H = 40, 22
RES = 0.1  # 10 cm per cell; footprint radius = 2 cells


def _grid() -> bytes:
    rows = []
    for r in range(H):
        row = []
        for c in range(W):
            if r in (0, H - 1) or c in (0, W - 1):
                row.append(0)
            elif c < 20:
                row.append(1)
            else:
                row.append(2)
        rows.append(bytes(row))
    return b"".join(rows)


def _layout() -> MapLayout:
    grid = _grid()
    comp = lz4.block.compress(grid, store_size=False)
    return MapLayout.from_json(
        {
            "data": {
                "width": W,
                "height": H,
                "resolution": RES,
                "x_min": 0.0,
                "y_min": 0.0,
                "mapId": 1,
                "map": base64.b64encode(comp).decode(),
            }
        }
    )


def _mm(col: float, row: float) -> list[int]:
    return [int((col + 0.5) * RES * 1000), int((row + 0.5) * RES * 1000)]


def _lawnmower(col_from: int, col_to: int) -> list[list[int]]:
    pts = []
    for row in range(1, H - 1, 3):
        cols = range(col_from, col_to + 1)
        pts += [_mm(c, row) for c in (cols if row % 2 else reversed(cols))]
    return pts


class Robot:
    """Drives the tracker like the client would."""

    def __init__(self, layout: MapLayout | None) -> None:
        self.tracker = history.CleaningTracker()
        self.layout = layout
        self.now = 1000.0
        self.status = "fullcharge"
        self.command_rooms = None
        self.command_time = None
        self.path_id = 1
        self.points: list[list[int]] = []
        self.event_seq = 0
        self.event = None
        self.clean_time = 0
        self.step()  # first update: idle in the dock

    def step(self):
        self.now += 1
        return self.tracker.update(
            now=self.now,
            status=self.status,
            command_rooms=self.command_rooms,
            command_time=self.command_time,
            path_id=self.path_id,
            points=self.points,
            event_seq=self.event_seq,
            event=self.event,
            layout=self.layout,
            clean_time=self.clean_time,
        )

    def command(self, rooms):
        self.command_rooms, self.command_time = rooms, self.now
        return self.step()

    def start(self, status="selectroom"):
        self.status = status
        self.path_id += 1
        self.points = []
        return self.step()

    def drive(self, pts):
        self.points = self.points + pts
        return self.step()

    def finish(self):
        self.event_seq += 1
        self.event = history.EVENT_FINISHED
        self.status = "tocharge"
        return self.step()

    def dock(self):
        self.status = "chargring"
        return self.step()


def test_room_command_counts_commanded_rooms() -> None:
    robot = Robot(_layout())
    robot.command([2])
    robot.start()
    robot.drive(_lawnmower(1, 38))  # drives through room 1 too
    assert robot.finish() == [2]


def test_without_map_uses_command() -> None:
    robot = Robot(None)
    robot.command([1, 2])
    robot.start()
    assert robot.finish() == [1, 2]


def test_whole_home_uses_path_coverage() -> None:
    robot = Robot(_layout())
    robot.start(status="smart")
    robot.drive(_lawnmower(1, 38))
    assert robot.finish() == [1, 2]


def test_transit_does_not_count() -> None:
    robot = Robot(_layout())
    robot.start(status="smart")
    robot.drive(_lawnmower(20, 38))  # cleans room 2
    robot.drive([_mm(c, 10) for c in range(1, 20)])  # crosses room 1 once
    assert robot.finish() == [2]


def test_without_map_and_command_nothing() -> None:
    robot = Robot(None)
    robot.start(status="smart")
    assert not robot.finish()


def test_interrupted_task_is_discarded() -> None:
    robot = Robot(_layout())
    robot.command([1])
    robot.start()
    robot.drive(_lawnmower(1, 19))
    robot.status = "tocharge"  # sent home, no "finished" event
    assert robot.step() is None
    assert robot.dock() is None
    assert not robot.tracker.active


def test_old_command_is_ignored() -> None:
    robot = Robot(_layout())
    robot.command([1])
    robot.now += history.COMMAND_WINDOW + 10
    robot.start(status="smart")
    robot.drive(_lawnmower(20, 38))
    assert robot.finish() == [2]


def test_finish_event_while_idle_is_ignored() -> None:
    robot = Robot(_layout())
    assert robot.finish() is None


def _recharge_after_room_1(robot: Robot) -> None:
    robot.start(status="totaling")
    robot.clean_time = 1800
    robot.drive(_lawnmower(1, 19))
    robot.status = "tocharge"
    robot.step()
    assert robot.dock() is None


def test_task_continues_after_recharging() -> None:
    robot = Robot(_layout())
    _recharge_after_room_1(robot)
    robot.start(status="totaling")  # same task: the time did not go back
    robot.clean_time = 2400
    robot.drive(_lawnmower(20, 38))
    assert robot.finish() == [1, 2]


def test_new_task_after_interrupted_one_starts_clean() -> None:
    robot = Robot(_layout())
    _recharge_after_room_1(robot)
    robot.clean_time = 0
    robot.start(status="totaling")
    robot.drive(_lawnmower(20, 38))
    assert robot.finish() == [2]


def test_new_task_with_stale_time_starts_clean() -> None:
    robot = Robot(_layout())
    _recharge_after_room_1(robot)
    robot.start(status="totaling")  # the old time is still showing...
    robot.clean_time = 1  # ...and then restarts
    robot.step()
    robot.drive(_lawnmower(20, 38))
    assert robot.finish() == [2]


def test_room_command_after_interrupted_task() -> None:
    robot = Robot(_layout())
    _recharge_after_room_1(robot)
    robot.command([2])
    robot.start()
    robot.clean_time = 1
    robot.step()
    assert robot.finish() == [2]
