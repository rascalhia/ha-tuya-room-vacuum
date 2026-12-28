"""Render a synthetic example map for the docs (no real home data).

Usage:
  python scripts/make_example_map.py docs/images/example_map.png
  python scripts/make_example_map.py --realistic docs/images/realistic_map.png

The default map is idealised (straight walls, full rooms). --realistic imitates
what a robot really records: ragged edges and gaps where furniture stands.

Requires Pillow and lz4 (pip install pillow lz4).
"""

import base64
import importlib.util
import pathlib
import random
import sys

import lz4.block

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "vacuum_map", ROOT / "custom_components" / "tuya_room_vacuum" / "vacuum_map.py"
)
vm = importlib.util.module_from_spec(_spec)
sys.modules["vacuum_map"] = vm
_spec.loader.exec_module(vm)

W, H = 170, 200
RES = 0.05  # m/px
WALL, OUT = vm.PIXEL_WALL, vm.PIXEL_UNKNOWN

NAMES = {
    1: "Banheiro",
    2: "Sala",
    3: "Escritório",
    4: "Visita",
    5: "Suíte",
    6: "Cozinha",
    7: "Corredor",
    8: "Sacada",
}

# Rooms in image coordinates (x0, y0, x1, y1), y grows downwards.
ROOMS = {
    5: (10, 10, 72, 72),
    1: (72, 10, 102, 46),
    4: (102, 10, 160, 72),
    7: (72, 46, 102, 112),
    3: (10, 72, 72, 112),
    6: (102, 72, 160, 112),
    2: (10, 112, 128, 186),
    8: (128, 112, 160, 186),
}
# Door openings across the 2 px walls: (x0, y0, x1, y1, room that fills the gap)
DOORS = [
    (78, 45, 96, 47, 7),  # corridor <-> bathroom
    (71, 24, 73, 40, 5),  # suite <-> bathroom
    (71, 52, 73, 68, 7),  # corridor <-> suite
    (101, 52, 103, 68, 7),  # corridor <-> guest room
    (71, 82, 73, 100, 7),  # corridor <-> office
    (101, 82, 103, 100, 7),  # corridor <-> kitchen
    (76, 111, 98, 113, 2),  # corridor <-> living room
    (106, 111, 126, 113, 2),  # open kitchen
    (127, 135, 129, 165, 8),  # balcony door
]


def build_grid() -> bytearray:
    g = bytearray([OUT]) * (W * H)

    def rect(x0, y0, x1, y1, v):
        for y in range(max(0, y0), min(H, y1)):
            g[y * W + max(0, x0) : y * W + min(W, x1)] = bytes([v]) * (min(W, x1) - max(0, x0))

    for x0, y0, x1, y1 in ROOMS.values():
        rect(x0 - 1, y0 - 1, x1 + 1, y1 + 1, WALL)
    for room, (x0, y0, x1, y1) in ROOMS.items():
        rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1, room)
    for x0, y0, x1, y1, room in DOORS:
        rect(x0, y0, x1, y1, room)

    # Furniture legs and small obstacles
    rnd = random.Random(7)
    for room, (x0, y0, x1, y1) in ROOMS.items():
        for _ in range(3 if room != 7 else 0):
            x, y = rnd.randrange(x0 + 6, x1 - 6), rnd.randrange(y0 + 6, y1 - 6)
            rect(x, y, x + 2, y + 2, WALL)
    rect(30, 124, 70, 131, WALL)  # sofa
    return g


REAL_NAMES = {1: "Quarto", 2: "Banheiro", 3: "Cozinha", 4: "Corredor", 5: "Sala"}
REAL_ROOMS = {
    1: (10, 10, 78, 78),
    2: (78, 10, 112, 56),
    3: (112, 10, 160, 78),
    4: (78, 56, 112, 100),
    5: (10, 100, 160, 186),
}
REAL_DOORS = [
    (86, 54, 100, 59, 4),  # corridor <-> bathroom
    (75, 60, 81, 74, 4),  # corridor <-> bedroom
    (109, 60, 115, 74, 4),  # corridor <-> kitchen
    (84, 97, 104, 103, 4),  # corridor <-> living room
]
# Furniture the robot cannot enter: (x0, y0, x1, y1)
FURNITURE = [
    (8, 24, 48, 56),  # bed
    (58, 8, 79, 20),  # wardrobe
    (100, 8, 113, 30),  # shower
    (146, 8, 162, 64),  # kitchen counter
    (8, 118, 26, 160),  # sofa
    (128, 172, 162, 188),  # TV stand
    (142, 98, 162, 114),  # bookcase
]
CHAIR_LEGS = [(x, y) for x in (82, 92, 102, 112) for y in (134, 150)]


def build_realistic_grid() -> bytearray:
    """Rooms as a robot sees them: uneven borders, unexplored furniture areas."""
    rnd = random.Random(11)
    g = bytearray([OUT]) * (W * H)

    def ragged(x0, y0, x1, y1, v):
        """Fill a rectangle whose four sides wobble by up to one pixel."""
        top = bottom = 0
        sides = []
        for y in range(y0, y1):
            if (y - y0) % 4 == 0:
                sides = [rnd.randint(0, 1), rnd.randint(0, 1)]
            for x in range(x0 + sides[0], x1 - sides[1]):
                if x % 5 == 0:
                    top, bottom = (x // 5 * 7) % 3 // 2, (x // 5 * 5) % 4 // 3
                if y0 + top <= y < y1 - bottom:
                    g[y * W + x] = v

    for room, (x0, y0, x1, y1) in REAL_ROOMS.items():
        ragged(x0 + 1, y0 + 1, x1 - 1, y1 - 1, room)
    for x0, y0, x1, y1, room in REAL_DOORS:
        for y in range(y0, y1):
            g[y * W + x0 : y * W + x1] = bytes([room]) * (x1 - x0)
    for box in FURNITURE:
        ragged(*box, OUT)
    for x, y in CHAIR_LEGS:
        for dy in range(2):
            g[(y + dy) * W + x : (y + dy) * W + x + 2] = bytes([WALL]) * 2

    # Obstacles are only seen at the border of the floor, with some misses
    floor = bytes(g)
    around = (-1, 1, -W, W, -W - 1, -W + 1, W - 1, W + 1)
    for y in range(1, H - 1):
        for x in range(1, W - 1):
            i = y * W + x
            near_floor = any(floor[i + d] not in (OUT, WALL) for d in around)
            if floor[i] == OUT and near_floor and rnd.random() < 0.93:
                g[i] = WALL
    return g


def render(grid: bytearray, names, dock_px, zone_px, path_px) -> bytes:
    flipped = b"".join(bytes(grid[y * W : (y + 1) * W]) for y in reversed(range(H)))
    comp = lz4.block.compress(flipped, store_size=False, mode="high_compression")

    def mm(px, py):  # image pixel -> robot millimetres
        return [int(px * RES * 1000), int((H - py) * RES * 1000)]

    dock = mm(*dock_px)
    doc = {
        "infoType": 20002,
        "data": {
            "width": W,
            "height": H,
            "resolution": RES,
            "x_min": 0.0,
            "y_min": 0.0,
            "mapId": 1,
            "chargeHandlePos": dock,
            "area": [{"active": "forbid", "vertexs": [mm(*pt) for pt in zone_px]}],
            "lz4_len": len(comp),
            "map": base64.b64encode(comp).decode(),
        },
    }
    layout = vm.MapLayout.from_json(doc)

    path = [dock] + [mm(*pt) for pt in path_px]
    base = vm.render_base(layout, names, scale=4)
    return vm.render_png(base, layout, path, path[-1], scale=4)


def zigzag(x: int, x_end: int, y_top: int, y_bottom: int) -> list[tuple[int, int]]:
    points = []
    while x < x_end:
        points += [(x, y_bottom), (x, y_top), (x + 5, y_top), (x + 5, y_bottom)]
        x += 10
    return points


def main(args: list[str]) -> None:
    realistic = "--realistic" in args
    out = next((a for a in args if not a.startswith("--")), "example_map.png")
    if realistic:
        png = render(
            build_realistic_grid(),
            REAL_NAMES,
            dock_px=(60, 182),
            zone_px=[(12, 62), (30, 62), (30, 76), (12, 76)],
            path_px=zigzag(34, 72, 160, 178),
        )
    else:
        png = render(
            build_grid(),
            NAMES,
            dock_px=(20, 183),
            zone_px=[(132, 116), (156, 116), (156, 132), (132, 132)],
            path_px=zigzag(22, 120, 154, 180)[:27],
        )
    pathlib.Path(out).write_bytes(png)


if __name__ == "__main__":
    main(sys.argv[1:])
