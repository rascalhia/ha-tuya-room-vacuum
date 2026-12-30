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
    client = await _setup(hass, config_entry, fake_client)
    client.dps |= {"109": "max", "130": "QUJDREVGMDEyMzQ1", "131": "MTIzYWJjZGVmMTIzYWJjZGVmMTI="}
    client.dps["105"] = "dustcenterworking"
    client.last_command = {
        "dInfo": {"userId": "user-secret"},
        "data": {"cmds": [{"data": {"mapId": 987654321, "segmentId": [2]}, "infoType": 21023}]},
    }
    config_entry.runtime_data.map.last_error = "download failed: https://example.com/map?sign=abc"
    diag = await async_get_config_entry_diagnostics(hass, config_entry)
    data = diag["entry"]["data"]
    for key in ("local_key", "host", "device_id", "map_id"):
        assert data[key] == "**REDACTED**"
    dps = diag["device"]["dps"]
    assert dps["105"] == "dustcenterworking"
    assert dps["109"] == "max"
    assert dps["130"] == "<16 chars>"
    assert diag["entry"]["options"]["segment_names"] == [1, 2, 3]
    assert diag["map_cloud"]["last_error"] == "download failed"
    command = diag["device"]["last_command"]["data"]["cmds"][0]
    assert command["data"]["segmentId"] == [2]
    assert diag["map"] is None
    text = json.dumps(diag)
    for secret in ("0123456789abcdef", "user-secret", "987654321", "MTIzYWJj", "Kitchen", "sign="):
        assert secret not in text


async def test_times_are_whole_numbers(hass: HomeAssistant, config_entry, fake_client) -> None:
    client = await _setup(hass, config_entry, fake_client)
    time_id = _entity_id(hass, "sensor", "_clean_time")
    for seconds, minutes in ((2, "0"), (541, "9"), (3611, "60")):
        client.dps["107"] = seconds
        client.push()
        await hass.async_block_till_done()
        assert hass.states.get(time_id).state == minutes
    assert hass.states.get(time_id).attributes["unit_of_measurement"] == "min"

    client.dps["116"] = 330911
    client.push()
    await hass.async_block_till_done()
    total = hass.states.get(_entity_id(hass, "sensor", "_total_time"))
    assert total.state == "91.9"
    assert total.attributes["unit_of_measurement"] == "h"


async def test_times_after_update_from_0_6_1(
    hass: HomeAssistant, config_entry, fake_client
) -> None:
    """0.6.1 stored "show in minutes/hours" in the entity registry."""
    config_entry.add_to_hass(hass)
    registry = er.async_get(hass)
    for key, unit in (("clean_time", "min"), ("total_time", "h")):
        entry = registry.async_get_or_create(
            "sensor", DOMAIN, f"{config_entry.unique_id}_{key}", config_entry=config_entry
        )
        registry.async_update_entity_options(
            entry.entity_id, "sensor.private", {"suggested_unit_of_measurement": unit}
        )
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    client = fake_client.instances[-1]
    client.dps |= {"107": 3611, "116": 330911}
    client.push()
    await hass.async_block_till_done()
    assert hass.states.get(_entity_id(hass, "sensor", "_clean_time")).state == "60"
    assert hass.states.get(_entity_id(hass, "sensor", "_total_time")).state == "91.9"


async def test_whole_home_status(hass: HomeAssistant, config_entry, fake_client) -> None:
    client = await _setup(hass, config_entry, fake_client)
    client.dps |= {"101": True, "104": "smart", "105": "totaling"}
    client.push()
    await hass.async_block_till_done()
    assert hass.states.get(_entity_id(hass, "vacuum", "_vacuum")).state == "cleaning"
    assert hass.states.get(_entity_id(hass, "sensor", "_status")).state == "totaling"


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


async def test_status_attribute_for_cards(hass: HomeAssistant, config_entry, fake_client) -> None:
    client = await _setup(hass, config_entry, fake_client)
    vacuum_id = _entity_id(hass, "vacuum", "_vacuum")
    for dps, state, status in (
        ({"105": "chargring"}, "docked", "charging"),
        ({"105": "fullcharge"}, "docked", "docked"),
        ({"105": "dustcenterworking"}, "docked", "docked"),
        ({"105": "tocharge"}, "returning", "returning"),
        ({"105": "selectroom", "101": True}, "cleaning", "segment_cleaning"),
        ({"105": "totaling", "101": True}, "cleaning", "cleaning"),
        ({"105": "selectroom", "101": True, "102": True}, "paused", "paused"),
        ({"105": "fault"}, "error", "error"),
        ({}, "unknown", None),
    ):
        client.push(dps=dps)
        await hass.async_block_till_done()
        vacuum = hass.states.get(vacuum_id)
        assert vacuum.state == state
        assert vacuum.attributes["status"] == status
