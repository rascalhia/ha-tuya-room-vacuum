"""Setup, entities, commands, last-cleaned history and diagnostics."""

from __future__ import annotations

import base64
import json

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, issue_registry as ir

from custom_components.tuya_room_vacuum.const import DOMAIN
from custom_components.tuya_room_vacuum.diagnostics import async_get_config_entry_diagnostics


async def _setup(hass: HomeAssistant, config_entry, fake_client):
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return fake_client.instances[-1]


def _entity_id(hass: HomeAssistant, domain: str, unique_suffix: str) -> str:
    registry = er.async_get(hass)
    entry = next(
        e
        for e in registry.entities.values()
        if e.domain == domain and e.unique_id.endswith(unique_suffix)
    )
    return entry.entity_id


async def test_setup_and_unload(hass: HomeAssistant, config_entry, fake_client) -> None:
    await _setup(hass, config_entry, fake_client)
    assert config_entry.state is ConfigEntryState.LOADED

    vacuum = hass.states.get(_entity_id(hass, "vacuum", "_vacuum"))
    assert vacuum.state == "docked"
    assert vacuum.attributes["raw_status"] == "fullcharge"

    status = hass.states.get(_entity_id(hass, "sensor", "_status"))
    assert status.state == "fullcharge"
    battery = hass.states.get(_entity_id(hass, "sensor", "_battery"))
    assert battery.state == "100"

    assert len(hass.states.async_all("button")) == 3  # one per room, no cloud -> no refresh

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.NOT_LOADED


async def test_room_button_sends_command(hass: HomeAssistant, config_entry, fake_client) -> None:
    client = await _setup(hass, config_entry, fake_client)
    await hass.services.async_call(
        "button", "press", {"entity_id": _entity_id(hass, "button", "_clean_room_2")}, blocking=True
    )
    payload = json.loads(base64.b64decode(client.sent[-1][127]))
    room_cmd = payload["data"]["cmds"][0]["data"]
    assert room_cmd["segmentId"] == [2]
    assert room_cmd["mapId"] == 42


async def test_send_command_clean_rooms(hass: HomeAssistant, config_entry, fake_client) -> None:
    client = await _setup(hass, config_entry, fake_client)
    await hass.services.async_call(
        "vacuum",
        "send_command",
        {
            "entity_id": _entity_id(hass, "vacuum", "_vacuum"),
            "command": "clean_rooms",
            "params": {"rooms": [1, 3]},
        },
        blocking=True,
    )
    payload = json.loads(base64.b64decode(client.sent[-1][127]))
    assert payload["data"]["cmds"][0]["data"]["segmentId"] == [1, 3]


async def test_last_cleaned_updates_on_finished_task(
    hass: HomeAssistant, config_entry, fake_client
) -> None:
    client = await _setup(hass, config_entry, fake_client)
    sensor_id = _entity_id(hass, "sensor", "_last_cleaned_2")
    assert hass.states.get(sensor_id).state == "unknown"

    # Robot echoes a room command, cleans, sends "finished" and returns.
    client.push(last_segments=[2], last_command_time=__import__("time").monotonic())
    client.dps["105"] = "selectroom"
    client.dps["101"] = True
    client.push()
    await hass.async_block_till_done()
    assert hass.states.get(_entity_id(hass, "vacuum", "_vacuum")).state == "cleaning"

    client.dps["105"] = "tocharge"
    client.push(event_seq=1, last_event="6")
    await hass.async_block_till_done()

    assert hass.states.get(sensor_id).state not in ("unknown", "unavailable")
    assert hass.states.get(_entity_id(hass, "sensor", "_last_cleaned_1")).state == "unknown"


async def test_interrupted_task_does_not_update(
    hass: HomeAssistant, config_entry, fake_client
) -> None:
    client = await _setup(hass, config_entry, fake_client)
    sensor_id = _entity_id(hass, "sensor", "_last_cleaned_1")
    client.push(last_segments=[1], last_command_time=__import__("time").monotonic())
    client.dps["105"] = "selectroom"
    client.push()
    client.dps["105"] = "chargring"
    client.push()
    await hass.async_block_till_done()
    assert hass.states.get(sensor_id).state == "unknown"


async def test_diagnostics_redacts_secrets(hass: HomeAssistant, config_entry, fake_client) -> None:
    await _setup(hass, config_entry, fake_client)
    diag = await async_get_config_entry_diagnostics(hass, config_entry)
    data = diag["entry"]["data"]
    for key in ("local_key", "host", "device_id"):
        assert data[key] == "**REDACTED**"
    assert diag["device"]["dps"]["105"] == "fullcharge"
    assert diag["map"] is None
    assert "0123456789abcdef" not in json.dumps(diag)


async def test_status_refused_raises_and_clears_repair(
    hass: HomeAssistant, config_entry, fake_client
) -> None:
    client = await _setup(hass, config_entry, fake_client)
    issues = ir.async_get(hass)
    issue_id = f"status_refused_{config_entry.entry_id}"
    vacuum_id = _entity_id(hass, "vacuum", "_vacuum")
    assert issues.async_get_issue(DOMAIN, issue_id) is None

    client.push(dps={}, status_refused=True)
    await hass.async_block_till_done()
    assert issues.async_get_issue(DOMAIN, issue_id) is not None
    assert hass.states.get(vacuum_id).state == "unknown"

    # Commands keep working in this state.
    await hass.services.async_call("vacuum", "start", {"entity_id": vacuum_id}, blocking=True)
    assert client.sent[-1] == {101: True}

    client.push(dps={"105": "fullcharge"}, status_refused=False)
    await hass.async_block_till_done()
    assert issues.async_get_issue(DOMAIN, issue_id) is None
    assert hass.states.get(vacuum_id).state == "docked"
