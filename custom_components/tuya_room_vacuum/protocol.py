"""Encode/decode the JSON DPs (DP123 and DP127). No Home Assistant dependency."""

from __future__ import annotations

import base64
import json
import time
from typing import Any

from .const import (
    INFO_TYPE_ENVELOPE,
    INFO_TYPE_MODE,
    INFO_TYPE_ROOM_CLEAN,
    MODE_ROOM_CLEAN,
)

MAX_PATH_POINTS = 5000


def decode_json_dp(value: Any) -> dict[str, Any] | None:
    """Decode a raw DP (base64 JSON). Return None if it is not JSON."""
    if not isinstance(value, str) or not value:
        return None
    try:
        raw = base64.b64decode(value, validate=True)
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def build_room_clean(map_id: int, segment_ids: list[int], ts_ms: int | None = None) -> str:
    """Build the room-clean command (DP127) as base64."""
    if ts_ms is None:
        ts_ms = int(time.time() * 1000)
    payload = {
        "dInfo": {"ts": str(ts_ms), "userId": "0"},
        "data": {
            "cmds": [
                {
                    "data": {
                        "cleanId": [-3],
                        "extraAreas": [],
                        "mapId": int(map_id),
                        "segmentId": [int(s) for s in segment_ids],
                    },
                    "infoType": INFO_TYPE_ROOM_CLEAN,
                },
                {"data": {"mode": MODE_ROOM_CLEAN}, "infoType": INFO_TYPE_MODE},
            ],
            "mainCmds": [INFO_TYPE_MODE],
        },
        "infoType": INFO_TYPE_ENVELOPE,
        "message": "ok",
    }
    return base64.b64encode(
        json.dumps(payload, separators=(",", ":")).encode()
    ).decode()


def extract_command_info(data: dict[str, Any]) -> tuple[int | None, list[int] | None]:
    """Extract (mapId, segmentId) from a decoded DP127, if present."""
    cmds = (data.get("data") or {}).get("cmds") or []
    for cmd in cmds:
        inner = cmd.get("data") if isinstance(cmd, dict) else None
        if isinstance(inner, dict) and "mapId" in inner:
            segs = inner.get("segmentId")
            try:
                map_id = int(inner["mapId"])
            except (TypeError, ValueError):
                continue
            return map_id, [int(s) for s in segs] if isinstance(segs, list) else None
    return None, None


class PathTracker:
    """Rebuild the cleaning path from the chunks sent on DP123."""

    def __init__(self) -> None:
        self.path_id: int | None = None
        self.points: list[list[int]] = []

    @property
    def position(self) -> list[int] | None:
        return self.points[-1] if self.points else None

    def update(self, data: dict[str, Any]) -> bool:
        """Apply a decoded DP123. Return True if something changed."""
        body = data.get("data")
        if not isinstance(body, dict) or "posArray" not in body:
            return False
        path_id = body.get("pathID")
        if path_id != self.path_id:
            self.path_id = path_id
            self.points = []
        pos = [p for p in body.get("posArray") or [] if isinstance(p, list) and len(p) == 2]
        start = body.get("startPos") or 0
        if not isinstance(start, int) or start < 0:
            start = len(self.points)
        if start > len(self.points):
            # missed chunk: append to what we have
            start = len(self.points)
        self.points[start : start + len(pos)] = pos
        if len(self.points) > MAX_PATH_POINTS:
            self.points = self.points[-MAX_PATH_POINTS:]
        return bool(pos) or path_id is not None
