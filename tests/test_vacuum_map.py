"""Tests for the cloud map decoder/renderer, using a synthetic map."""

import base64

import lz4.block
import pytest
from trv import vacuum_map as vm

W, H = 6, 4
# fmt: off
GRID = bytes(
    [
        127, 0, 0, 0, 0, 127,
        0, 1, 1, 2, 2, 0,
        0, 1, 1, 2, 255, 0,
        127, 0, 0, 0, 0, 127,
    ]
)
# fmt: on


def _layout_doc(grid: bytes = GRID) -> dict:
    comp = lz4.block.compress(grid, store_size=False, mode="high_compression")
    return {
        "data": {
            "width": W,
            "height": H,
            "resolution": 0.05,
            "x_min": 0.0,
            "y_min": 0.0,
            "mapId": 42,
            "chargeHandlePos": [100, 100],
            "area": [{"active": "forbid", "vertexs": [[0, 0], [50, 0], [50, 50], [0, 50]]}],
            "lz4_len": len(comp),
            "map": base64.b64encode(comp).decode(),
        },
        "infoType": 20002,
    }


def test_lz4_roundtrip_matches_reference() -> None:
    data = bytes(range(256)) * 40 + b"\x7f" * 5000
    comp = lz4.block.compress(data, store_size=False)
    assert vm.lz4_block_decompress(comp, len(data)) == data


def test_lz4_rejects_truncated() -> None:
    comp = lz4.block.compress(b"abc" * 1000, store_size=False)
    with pytest.raises(vm.MapError):
        vm.lz4_block_decompress(comp[:-5], 3000)


def test_parse_layout() -> None:
    layout = vm.MapLayout.from_json(_layout_doc())
    assert layout.map_id == 42
    assert layout.grid == GRID
    assert sorted(layout.rooms) == [1, 2]
    assert layout.rooms[1] == pytest.approx((1.5, 1.5))
    assert layout.dock == (100, 100)
    assert len(layout.zones) == 1


def test_to_pixel_flips_vertically() -> None:
    layout = vm.MapLayout.from_json(_layout_doc())
    # 100 mm = 0.1 m = 2 px from the origin; y is flipped
    assert layout.to_pixel(100, 100) == pytest.approx((2.0, H - 2.0))


def test_invalid_layout() -> None:
    with pytest.raises(vm.MapError):
        vm.MapLayout.from_json({"data": {"width": 2}})


def test_render_png() -> None:
    layout = vm.MapLayout.from_json(_layout_doc())
    base = vm.render_base(layout, {1: "Kitchen"}, scale=4)
    png = vm.render_png(base, layout, [[0, 0], [100, 100]], [100, 100], scale=4)
    assert png.startswith(b"\x89PNG")
