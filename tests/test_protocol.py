"""Tests for the DP127/DP123 JSON protocol helpers."""

import base64
import json

from trv import protocol

# Room-clean command as captured from the vendor app (KaBuM! Smart 900);
# the map ID and timestamp are replaced by example values.
CAPTURED = (
    '{"dInfo":{"ts":"1700000000000","userId":"0"},"data":{"cmds":[{"data":'
    '{"cleanId":[-3],"extraAreas":[],"mapId":1234567890,"segmentId":[4]},'
    '"infoType":21023},{"data":{"mode":"reAppointClean"},"infoType":21005}],'
    '"mainCmds":[21005]},"infoType":30000,"message":"ok"}'
)


def _b64(obj: str) -> str:
    return base64.b64encode(obj.encode()).decode()


def test_build_room_clean_matches_capture() -> None:
    built = protocol.build_room_clean(1234567890, [4], ts_ms=1700000000000)
    assert base64.b64decode(built).decode() == CAPTURED


def test_extract_command_info() -> None:
    decoded = protocol.decode_json_dp(_b64(CAPTURED))
    assert protocol.extract_command_info(decoded) == (1234567890, [4])


def test_multiple_rooms() -> None:
    decoded = protocol.decode_json_dp(protocol.build_room_clean(1, [2, 6]))
    assert protocol.extract_command_info(decoded) == (1, [2, 6])


def test_decode_rejects_non_json() -> None:
    assert protocol.decode_json_dp("abc") is None
    assert protocol.decode_json_dp(True) is None
    assert protocol.decode_json_dp(_b64("[1,2]")) is None


def _path_msg(path_id: int, start: int, points: list) -> dict:
    body = {"data": {"pathID": path_id, "posArray": points, "startPos": start}}
    return protocol.decode_json_dp(_b64(json.dumps(body)))


def test_path_tracker_chunks_and_reset() -> None:
    tracker = protocol.PathTracker()
    tracker.update(_path_msg(1, 0, [[0, 0], [1, 1]]))
    tracker.update(_path_msg(1, 2, [[2, 2]]))
    assert tracker.points == [[0, 0], [1, 1], [2, 2]]
    assert tracker.position == [2, 2]
    tracker.update(_path_msg(2, 0, [[9, 9]]))
    assert tracker.points == [[9, 9]]
