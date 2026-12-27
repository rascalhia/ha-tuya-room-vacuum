"""Local client against a scripted tinytuya device."""

from __future__ import annotations

from collections.abc import Callable, Iterator
import time
from typing import Any, ClassVar

import pytest

from custom_components.tuya_room_vacuum import client as client_module
from custom_components.tuya_room_vacuum.client import DeviceError, TuyaVacuumClient, probe

REFUSED = {"Error": "Invalid JSON", "Err": "900", "Payload": "json obj data unvalid"}
STATUS = {"dps": {"105": "fullcharge", "106": 100}}
ARGS = ("eb0000000000000000test", "192.0.2.10", "0123456789abcdef", "3.3")


class FakeDevice:
    """Answers each status query with the next scripted result, then repeats the last."""

    script: ClassVar[list[Any]] = []
    instances: ClassVar[list[FakeDevice]] = []

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.disabledetect = False
        self.sent: list[tuple[int, Any]] = []
        FakeDevice.instances.append(self)

    def status(self) -> Any:
        assert self.disabledetect, "device22 detection must be off"
        return self.script.pop(0) if len(self.script) > 1 else self.script[0]

    def receive(self) -> None:
        time.sleep(0.005)

    def set_value(self, dp: int, value: Any, nowait: bool = False) -> None:
        self.sent.append((dp, value))

    def set_socketPersistent(self, persist: bool) -> None: ...

    def set_socketTimeout(self, timeout: float) -> None: ...

    def heartbeat(self, nowait: bool = False) -> None: ...

    def close(self) -> None: ...


@pytest.fixture
def make_client(monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[..., TuyaVacuumClient]]:
    FakeDevice.instances.clear()
    monkeypatch.setattr(client_module.tinytuya, "Device", FakeDevice)
    monkeypatch.setattr(client_module, "STATUS_POLL_INTERVAL", 0.02)
    monkeypatch.setattr(client_module, "RECONNECT_MIN", 0.02)
    clients: list[TuyaVacuumClient] = []

    def _make(*script: Any) -> TuyaVacuumClient:
        FakeDevice.script = list(script)
        client = TuyaVacuumClient(*ARGS)
        clients.append(client)
        client.start(lambda: None)
        return client

    yield _make
    for client in clients:
        client.stop()


def _wait(condition: Callable[[], bool]) -> None:
    deadline = time.monotonic() + 5
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.005)


def test_single_refusal_recovers_silently(make_client) -> None:
    client = make_client(REFUSED, STATUS)
    _wait(lambda: client.get(105) == "fullcharge")
    assert client.available
    assert not client.status_refused
    assert len(FakeDevice.instances) == 1


def test_repeated_refusal_is_reported_and_commands_work(make_client) -> None:
    client = make_client(STATUS, REFUSED)
    _wait(lambda: client.status_refused)
    assert client.available
    assert client.get(105) is None  # no stale status
    client.send({101: True})
    _wait(lambda: FakeDevice.instances[-1].sent == [(101, True)])

    FakeDevice.script = [STATUS]
    _wait(lambda: not client.status_refused and client.get(105) == "fullcharge")
    assert len(FakeDevice.instances) == 1


@pytest.mark.parametrize("empty", [None, {"devId": "x"}, {"dps": {}}])
def test_empty_first_status_is_not_a_connection(make_client, empty) -> None:
    client = make_client(empty)
    _wait(lambda: len(FakeDevice.instances) >= 2)  # keeps retrying
    assert not client.available

    FakeDevice.script = [STATUS]
    _wait(lambda: client.available and client.get(105) == "fullcharge")


@pytest.mark.parametrize("silence", [None, {"Err": "904", "Payload": None}])
def test_reconnects_when_data_stops(make_client, monkeypatch, silence) -> None:
    monkeypatch.setattr(client_module, "NO_DATA_TIMEOUT", 0.1)
    make_client(STATUS, silence)
    _wait(lambda: len(FakeDevice.instances) >= 2)


def test_probe_reports_refusal(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(client_module.tinytuya, "Device", FakeDevice)
    FakeDevice.script = [REFUSED]
    with pytest.raises(DeviceError, match="status_refused"):
        probe(*ARGS)


def test_unknown_status_is_logged_once(caplog: pytest.LogCaptureFixture) -> None:
    client = TuyaVacuumClient(*ARGS)
    for status in ("newstatus", "fullcharge", "newstatus", "totaling"):
        client._handle({"dps": {"105": status}})
    warnings = [r.getMessage() for r in caplog.records if r.levelname == "WARNING"]
    assert len(warnings) == 1
    assert "newstatus" in warnings[0]
