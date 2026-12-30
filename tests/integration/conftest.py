"""Fixtures: a fake robot client instead of tinytuya."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, ClassVar
from unittest.mock import patch

import pytest

from custom_components.tuya_room_vacuum.const import DOMAIN
from custom_components.tuya_room_vacuum.protocol import PathTracker

try:
    from pytest_homeassistant.common import MockConfigEntry
except ImportError:  # minimum supported Home Assistant, see requirements_test_min.txt
    from pytest_homeassistant_custom_component.common import MockConfigEntry

DEVICE_ID = "eb0000000000000000test"
ROOM_NAMES = "1=Kitchen\n2=Living room\n3=Office"


class FakeClient:
    """Stands in for TuyaVacuumClient."""

    instances: ClassVar[list[FakeClient]] = []

    def __init__(self, dev_id: str, host: str, key: str, version: str) -> None:
        self.dps: dict[str, Any] = {"101": False, "105": "fullcharge", "106": 100, "114": 3}
        self.available = False
        self.status_refused = False
        self.path = PathTracker()
        self.last_map_id: int | None = None
        self.last_segments: list[int] | None = None
        self.last_command: dict[str, Any] | None = None
        self.last_command_time: float | None = None
        self.event_seq = 0
        self.last_event: str | None = None
        self.sent: list[dict[int, Any]] = []
        self._notify: Callable[[], None] | None = None
        FakeClient.instances.append(self)

    def start(self, notify: Callable[[], None]) -> None:
        self._notify = notify
        self.available = True
        notify()

    def stop(self) -> None:
        self.available = False

    def send(self, dps: dict[int, Any]) -> None:
        self.sent.append(dps)

    def get(self, dp: int, default: Any = None) -> Any:
        return self.dps.get(str(dp), default)

    def push(self, **changes: Any) -> None:
        """Simulate a message from the robot (call from the event loop)."""
        for key, value in changes.items():
            setattr(self, key, value)
        assert self._notify is not None
        self._notify()


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture
def fake_client():
    FakeClient.instances.clear()
    with patch("custom_components.tuya_room_vacuum.TuyaVacuumClient", FakeClient):
        yield FakeClient


@pytest.fixture
def config_entry() -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="Robot",
        unique_id=DEVICE_ID,
        data={
            "host": "192.0.2.10",
            "device_id": DEVICE_ID,
            "local_key": "0123456789abcdef",
            "protocol_version": "3.3",
            "map_id": 42,
        },
        options={"segment_names": ROOM_NAMES, "model": "Test model"},
    )
