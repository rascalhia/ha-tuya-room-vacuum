"""Render a synthetic example map for the docs (no real home data).

Usage: python scripts/make_example_map.py docs/images/example_map.png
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


def main(out: str) -> None:
    grid = build_grid()
    flipped = b"".join(bytes(grid[y * W : (y + 1) * W]) for y in reversed(range(H)))
    comp = lz4.block.compress(flipped, store_size=False, mode="high_compression")

    def mm(px, py):  # image pixel -> robot millimetres
        return [int(px * RES * 1000), int((H - py) * RES * 1000)]

    dock = mm(20, 183)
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
            "area": [
                {
                    "active": "forbid",
                    "vertexs": [mm(132, 116), mm(156, 116), mm(156, 132), mm(132, 132)],
                }
            ],
            "lz4_len": len(comp),
            "map": base64.b64encode(comp).decode(),
        },
    }
    layout = vm.MapLayout.from_json(doc)

    # Zig-zag path from the dock into the living room
    path = [dock]
    x = 22
    while x < 120:
        path += [mm(x, 180), mm(x, 154)]
        x += 5
        path += [mm(x, 154), mm(x, 180)]
        x += 5
    path = path[:28]
    base = vm.render_base(layout, NAMES, scale=4)
    png = vm.render_png(base, layout, path, path[-1], scale=4)
    pathlib.Path(out).write_bytes(png)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "example_map.png")
