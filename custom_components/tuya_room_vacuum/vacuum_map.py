"""Decode and render the cloud map layout (JSON + LZ4 bitmap). No Home Assistant dependency."""

from __future__ import annotations

import base64
from dataclasses import dataclass, field
import io
from pathlib import Path
from typing import Any

PIXEL_WALL = 0
PIXEL_UNKNOWN = 127
PIXEL_UNASSIGNED = 255

# Room colours close to the vendor app (cycled when there are more rooms).
ROOM_COLORS = [
    (250, 205, 45),
    (70, 170, 140),
    (40, 140, 250),
    (245, 120, 120),
    (165, 225, 110),
    (80, 230, 195),
    (110, 225, 245),
    (240, 160, 165),
    (190, 150, 240),
    (255, 175, 90),
]
WALL_COLOR = (55, 60, 65)
UNASSIGNED_COLOR = (200, 200, 200)


class MapError(Exception):
    """Invalid or unsupported map data."""


def lz4_block_decompress(src: bytes, size: int) -> bytes:
    """Decompress a raw LZ4 block (no frame header) of known output size."""
    dst = bytearray()
    i, n = 0, len(src)
    try:
        while i < n:
            token = src[i]
            i += 1
            lit = token >> 4
            if lit == 15:
                while True:
                    b = src[i]
                    i += 1
                    lit += b
                    if b != 255:
                        break
            dst += src[i : i + lit]
            i += lit
            if i >= n:
                break
            offset = src[i] | (src[i + 1] << 8)
            i += 2
            if offset == 0 or offset > len(dst):
                raise MapError("invalid LZ4 offset")
            match = token & 15
            if match == 15:
                while True:
                    b = src[i]
                    i += 1
                    match += b
                    if b != 255:
                        break
            match += 4
            start = len(dst) - offset
            if offset >= match:
                dst += dst[start : start + match]
            else:
                for k in range(match):
                    dst.append(dst[start + k])
    except IndexError as err:
        raise MapError("truncated LZ4 data") from err
    if len(dst) < size:
        raise MapError(f"LZ4 output too short ({len(dst)} < {size})")
    return bytes(dst[:size])


@dataclass
class MapLayout:
    """A decoded map layout."""

    width: int
    height: int
    resolution: float
    x_min: float
    y_min: float
    map_id: int | None
    grid: bytes
    dock: tuple[int, int] | None = None
    zones: list[list[tuple[int, int]]] = field(default_factory=list)
    rooms: dict[int, tuple[float, float]] = field(default_factory=dict)  # id -> centroid (px)
    room_sizes: dict[int, int] = field(default_factory=dict)  # id -> pixel count

    @classmethod
    def from_json(cls, payload: dict[str, Any]) -> MapLayout:
        data = payload.get("data", payload)
        try:
            width, height = int(data["width"]), int(data["height"])
            raw = base64.b64decode(data["map"])
            grid = lz4_block_decompress(raw, width * height)
            layout = cls(
                width=width,
                height=height,
                resolution=float(data["resolution"]),
                x_min=float(data["x_min"]),
                y_min=float(data["y_min"]),
                map_id=int(data["mapId"]) if data.get("mapId") is not None else None,
                grid=grid,
            )
        except (KeyError, TypeError, ValueError) as err:
            raise MapError(f"unsupported layout: {err}") from err
        pos = data.get("chargeHandlePos")
        if isinstance(pos, list) and len(pos) == 2:
            layout.dock = (int(pos[0]), int(pos[1]))
        for area in data.get("area") or []:
            verts = area.get("vertexs") if isinstance(area, dict) else None
            if verts and area.get("active") == "forbid":
                layout.zones.append([(int(x), int(y)) for x, y in verts])
        layout.rooms, layout.room_sizes = layout._room_stats()
        return layout

    def _room_stats(self) -> tuple[dict[int, tuple[float, float]], dict[int, int]]:
        sums: dict[int, list[int]] = {}
        w = self.width
        for idx, value in enumerate(self.grid):
            if value in (PIXEL_WALL, PIXEL_UNKNOWN, PIXEL_UNASSIGNED):
                continue
            acc = sums.setdefault(value, [0, 0, 0])
            acc[0] += idx % w
            acc[1] += idx // w
            acc[2] += 1
        centroids = {room: (sx / n, sy / n) for room, (sx, sy, n) in sorted(sums.items())}
        sizes = {room: n for room, (_, _, n) in sorted(sums.items())}
        return centroids, sizes

    def grid_cell(self, x_mm: float, y_mm: float) -> tuple[int, int] | None:
        """Map millimetres -> (column, row) in the raw grid, or None if outside."""
        col = int((x_mm / 1000 - self.x_min) / self.resolution)
        row = int((y_mm / 1000 - self.y_min) / self.resolution)
        if 0 <= col < self.width and 0 <= row < self.height:
            return col, row
        return None

    def room_at_cell(self, col: int, row: int) -> int | None:
        value = self.grid[row * self.width + col]
        if value in (PIXEL_WALL, PIXEL_UNKNOWN, PIXEL_UNASSIGNED):
            return None
        return value

    def to_pixel(self, x_mm: float, y_mm: float) -> tuple[float, float]:
        """Map millimetres -> pixel in the (vertically flipped) image."""
        px = (x_mm / 1000 - self.x_min) / self.resolution
        py = (y_mm / 1000 - self.y_min) / self.resolution
        return px, self.height - py


def _palette() -> list[int]:
    pal = [0, 0, 0] * 256
    for value in range(1, 127):
        r, g, b = ROOM_COLORS[(value - 1) % len(ROOM_COLORS)]
        pal[value * 3 : value * 3 + 3] = [r, g, b]
    pal[PIXEL_WALL * 3 : PIXEL_WALL * 3 + 3] = list(WALL_COLOR)
    pal[PIXEL_UNASSIGNED * 3 : PIXEL_UNASSIGNED * 3 + 3] = list(UNASSIGNED_COLOR)
    return pal


FONT_PATH = Path(__file__).parent / "fonts" / "DejaVuSans-Bold-Latin.ttf"


def _font(size: int):
    from PIL import ImageFont

    try:
        return ImageFont.truetype(str(FONT_PATH), size)
    except OSError:
        return ImageFont.load_default(size=size)


def render_base(layout: MapLayout, names: dict[int, str], scale: int = 4):
    """Render rooms, walls, no-go zones, dock and labels. Returns a PIL RGBA image."""
    from PIL import Image, ImageDraw

    img = Image.frombytes("P", (layout.width, layout.height), layout.grid)
    img.putpalette(_palette())
    img.info["transparency"] = PIXEL_UNKNOWN
    img = img.convert("RGBA").transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    img = img.resize((layout.width * scale, layout.height * scale), Image.Resampling.NEAREST)

    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    def sc(pt: tuple[float, float]) -> tuple[float, float]:
        return pt[0] * scale, pt[1] * scale

    for zone in layout.zones:
        poly = [sc(layout.to_pixel(x, y)) for x, y in zone]
        draw.polygon(poly, fill=(230, 60, 60, 28), outline=(230, 60, 60, 200), width=2)

    font = _font(max(12, 5 * scale))
    for room, (cx, cy) in layout.rooms.items():
        label = names.get(room) or str(room)
        x, y = sc((cx, layout.height - cy))
        draw.text(
            (x, y),
            label,
            font=font,
            anchor="mm",
            fill=(255, 255, 255, 255),
            stroke_width=max(1, scale // 2),
            stroke_fill=(0, 0, 0, 200),
        )

    if layout.dock:
        x, y = sc(layout.to_pixel(*layout.dock))
        r = 2.5 * scale
        draw.ellipse(
            [x - r, y - r, x + r, y + r],
            fill=(60, 200, 90, 255),
            outline=(255, 255, 255, 255),
            width=2,
        )

    return Image.alpha_composite(img, overlay)


def render_png(
    base,
    layout: MapLayout,
    path: list[list[int]] | None,
    position: list[int] | None,
    scale: int = 4,
) -> bytes:
    """Draw the path and robot on top of a base image and return PNG bytes."""
    from PIL import ImageDraw

    img = base.copy()
    draw = ImageDraw.Draw(img)
    if path and len(path) > 1:
        pts = [layout.to_pixel(x, y) for x, y in path]
        draw.line(
            [(x * scale, y * scale) for x, y in pts],
            fill=(255, 255, 255, 200),
            width=max(1, scale // 2),
            joint="curve",
        )
    if position:
        x, y = layout.to_pixel(*position)
        x, y = x * scale, y * scale
        r = 3 * scale
        draw.ellipse(
            [x - r, y - r, x + r, y + r],
            fill=(30, 110, 230, 255),
            outline=(255, 255, 255, 255),
            width=max(2, scale // 2),
        )
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()
