"""Local client (tinytuya) running in its own thread with a persistent connection."""

from __future__ import annotations

from collections.abc import Callable
import contextlib
import logging
import queue
import threading
import time
from typing import Any

import tinytuya

from .const import (
    DP_COMMAND,
    DP_EVENT,
    DP_PATH,
    DP_STATUS,
    HEARTBEAT_INTERVAL,
    IGNORED_ERRORS,
    NO_DATA_TIMEOUT,
    RECONNECT_MAX,
    RECONNECT_MIN,
    REFUSED_POLLS,
    SOCKET_TIMEOUT,
    STATUS_OPTIONS,
    STATUS_POLL_INTERVAL,
)
from .protocol import PathTracker, decode_json_dp, extract_command_info

_LOGGER = logging.getLogger(__name__)


class DeviceError(Exception):
    """Communication error with the vacuum."""


def _is_error(result: Any) -> str | None:
    if isinstance(result, dict) and "Err" in result:
        return str(result["Err"])
    return None


def is_status_refused(result: Any) -> bool:
    """True if the robot answered a status query with "json obj data unvalid"."""
    return _is_error(result) is not None and "data unvalid" in str(result.get("Payload"))


def _create_device(dev_id: str, host: str, key: str, version: float) -> tinytuya.Device:
    dev = tinytuya.Device(dev_id, host, key, version=version)
    # On "data unvalid", tinytuya switches to its "device22" mode for good and then only
    # queries DP 1, which these robots don't have: every later status comes back empty.
    dev.disabledetect = True
    return dev


def probe(dev_id: str, host: str, key: str, version: str) -> dict[str, Any]:
    """Connect once and return the DPs (used by the config flow). Blocking."""
    dev = _create_device(dev_id, host, key, float(version))
    dev.set_socketTimeout(5)
    try:
        result = dev.status()
    finally:
        dev.close()
    if is_status_refused(result):
        raise DeviceError("status_refused")
    err = _is_error(result)
    if err:
        raise DeviceError(err)
    if not isinstance(result, dict) or "dps" not in result:
        raise DeviceError("no_dps")
    return result["dps"]


class TuyaVacuumClient:
    """Keeps a local connection to the vacuum and publishes updates."""

    def __init__(self, dev_id: str, host: str, key: str, version: str) -> None:
        self._dev_id = dev_id
        self._host = host
        self._key = key
        self._version = float(version)
        self._queue: queue.Queue[dict[int, Any]] = queue.Queue()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._dev: tinytuya.Device | None = None
        self._notify: Callable[[], None] | None = None

        self.dps: dict[str, Any] = {}
        self.available = False
        self.status_refused = False  # connected, but the robot won't report its status
        self._refused_count = 0
        self._last_data = 0.0  # monotonic, last message with DPs
        self.path = PathTracker()
        self.last_map_id: int | None = None
        self.last_segments: list[int] | None = None
        self.last_command: dict[str, Any] | None = None
        self.last_command_time: float | None = None  # monotonic, when segments were seen
        self.event_seq = 0  # incremented for every non-"0" DP128 event
        self.last_event: str | None = None
        self._unknown_statuses: set[str] = set()  # already logged

    # ---- lifecycle -------------------------------------------------

    def start(self, notify: Callable[[], None]) -> None:
        """Start the thread. `notify` must be thread-safe (schedule on the HA loop)."""
        self._notify = notify
        self._thread = threading.Thread(
            target=self._run, name=f"tuya_room_vacuum_{self._dev_id[-6:]}", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        """Stop the thread (blocking, call from the executor)."""
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=10)

    # ---- API used by entities ----------------------------------------

    def send(self, dps: dict[int, Any]) -> None:
        """Queue DPs to be sent (thread-safe)."""
        if not self.available:
            raise DeviceError("offline")
        self._queue.put(dps)

    def get(self, dp: int, default: Any = None) -> Any:
        return self.dps.get(str(dp), default)

    # ---- thread ---------------------------------------------------------

    def _run(self) -> None:
        backoff = RECONNECT_MIN
        while not self._stop.is_set():
            try:
                self._session()
                backoff = RECONNECT_MIN
            except Exception as err:  # the thread must never die
                _LOGGER.debug("Connection to %s lost: %s", self._host, err)
            finally:
                if self._dev is not None:
                    with contextlib.suppress(Exception):
                        self._dev.close()
                    self._dev = None
                if self.available:
                    self.available = False
                    self._fire()
            if self._stop.wait(backoff):
                break
            backoff = min(backoff * 2, RECONNECT_MAX)

    def _session(self) -> None:
        dev = _create_device(self._dev_id, self._host, self._key, self._version)
        dev.set_socketPersistent(True)
        dev.set_socketTimeout(SOCKET_TIMEOUT)
        self._dev = dev

        result = dev.status()
        if is_status_refused(result):
            # Commands still work in this state, so stay connected.
            self._status_refused()
        elif _is_error(result):
            raise DeviceError(f"initial status failed: {result}")
        elif not isinstance(result, dict) or not result.get("dps"):
            raise DeviceError("initial status is empty")
        else:
            self._handle(result)
        self.available = True
        _LOGGER.info("Connected to %s", self._host)
        self._fire()

        last_hb = last_poll = self._last_data = time.monotonic()
        while not self._stop.is_set():
            # send pending commands
            while True:
                try:
                    dps = self._queue.get_nowait()
                except queue.Empty:
                    break
                _LOGGER.debug(
                    "Sending %s", {k: (v if k != DP_COMMAND else "<json>") for k, v in dps.items()}
                )
                if len(dps) == 1:
                    ((dp, value),) = dps.items()
                    res = dev.set_value(dp, value, nowait=True)
                else:
                    res = dev.set_multiple_values(dps, nowait=True)
                if (err := _is_error(res)) and err not in IGNORED_ERRORS:
                    raise DeviceError(f"send failed: {res}")

            data = dev.receive()
            if is_status_refused(data):
                self._status_refused()  # late answer to a status poll
            elif data:
                err = _is_error(data)
                if err and err not in IGNORED_ERRORS:
                    raise DeviceError(f"error received: {data}")
                if not err and self._handle(data):
                    self._fire()

            now = time.monotonic()
            if now - last_poll >= STATUS_POLL_INTERVAL:
                last_poll = last_hb = now
                res = dev.status()
                if is_status_refused(res):
                    self._status_refused()
                else:
                    err = _is_error(res)
                    if err and err not in IGNORED_ERRORS:
                        raise DeviceError(f"watchdog: {res}")
                    if not err and self._handle(res):
                        self._fire()
                    if time.monotonic() - self._last_data >= NO_DATA_TIMEOUT:
                        raise DeviceError("no data received")
            elif now - last_hb >= HEARTBEAT_INTERVAL:
                last_hb = now
                dev.heartbeat(nowait=True)

    def _status_refused(self) -> None:
        """Count a refused status query; report it once it is clearly not a one-off."""
        self._last_data = time.monotonic()  # the robot did answer: reconnecting won't help
        self._refused_count += 1
        if self.status_refused or self._refused_count < REFUSED_POLLS:
            return
        self.status_refused = True
        self.dps.clear()  # stale values would look like the current state
        _LOGGER.warning(
            "The vacuum at %s accepts commands but refuses to report its status "
            "(data unvalid). If its internet access is blocked, allow it for a few minutes",
            self._host,
        )
        self._fire()

    def _handle(self, data: Any) -> bool:
        """Process a message from the vacuum. Return True if state changed."""
        if not isinstance(data, dict):
            return False
        dps = data.get("dps")
        if not isinstance(dps, dict) or not dps:
            return False
        self._last_data = time.monotonic()
        self._refused_count = 0
        changed = self.status_refused
        if self.status_refused:
            self.status_refused = False
            _LOGGER.info("The vacuum at %s is reporting its status again", self._host)
        for raw_key, value in dps.items():
            key = str(raw_key)
            if key == str(DP_PATH):
                decoded = decode_json_dp(value)
                if decoded and self.path.update(decoded):
                    changed = True
                continue
            if key == str(DP_COMMAND):
                decoded = decode_json_dp(value)
                if decoded:
                    self.last_command = decoded
                    map_id, segs = extract_command_info(decoded)
                    if map_id is not None:
                        self.last_map_id = map_id
                    if segs is not None:
                        self.last_segments = segs
                        self.last_command_time = time.monotonic()
                    changed = True
                continue
            if (
                key == str(DP_EVENT)
                and key in self.dps  # the first status only reports the last code
                and str(value) not in ("", "0")
                and self.dps.get(key) != value
            ):
                # Events pulse "0" -> code; count each transition (status polls repeat
                # the last code and must not count again).
                self.event_seq += 1
                self.last_event = str(value)
                changed = True
            if key == str(DP_STATUS):
                self._check_status(value)
            if self.dps.get(key) != value:
                self.dps[key] = value
                changed = True
        return changed

    def _check_status(self, value: Any) -> None:
        """Log each status value this integration doesn't know, once."""
        status = str(value)
        if value in (None, "") or status in STATUS_OPTIONS or status in self._unknown_statuses:
            return
        self._unknown_statuses.add(status)
        _LOGGER.warning(
            "Unknown vacuum status %r (DP %s). Please report it, with what the vacuum was "
            "doing, at https://github.com/rascalhia/ha-tuya-room-vacuum/issues",
            status,
            DP_STATUS,
        )

    def _fire(self) -> None:
        if self._notify is not None:
            self._notify()
