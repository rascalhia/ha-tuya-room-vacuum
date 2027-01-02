"""Suction, water level and mop."""

from __future__ import annotations

from homeassistant.core import HomeAssistant

from .test_init import _entity_id, _setup


async def _call(hass: HomeAssistant, domain: str, service: str, entity_id: str, **data) -> None:
    await hass.services.async_call(domain, service, {"entity_id": entity_id, **data}, blocking=True)


async def test_suction_and_water(hass: HomeAssistant, config_entry, fake_client) -> None:
    client = await _setup(hass, config_entry, fake_client)
    client.dps |= {"109": "auto", "110": "mid"}
    client.push()
    await hass.async_block_till_done()
    suction = _entity_id(hass, "select", "_suction")
    water = _entity_id(hass, "select", "_water_level")
    vacuum = _entity_id(hass, "vacuum", "_vacuum")
    assert hass.states.get(suction).state == "auto"
    assert hass.states.get(water).state == "mid"
    assert hass.states.get(vacuum).attributes["fan_speed"] == "auto"
    assert hass.states.get(vacuum).attributes["fan_speed_list"] == [
        "quiet",
        "auto",
        "strong",
        "max",
    ]

    await _call(hass, "select", "select_option", suction, option="strong")
    await _call(hass, "select", "select_option", water, option="high")
    await _call(hass, "vacuum", "set_fan_speed", vacuum, fan_speed="quiet")
    assert client.sent == [{109: "strong"}, {110: "high"}, {109: "quiet"}]


async def test_locate(hass: HomeAssistant, config_entry, fake_client) -> None:
    client = await _setup(hass, config_entry, fake_client)
    await _call(hass, "vacuum", "locate", _entity_id(hass, "vacuum", "_vacuum"))
    assert client.sent == [{112: True}]


async def test_only_mop_needs_the_mop(hass: HomeAssistant, config_entry, fake_client) -> None:
    client = await _setup(hass, config_entry, fake_client)
    client.dps |= {"138": False, "141": False}
    client.push()
    await hass.async_block_till_done()
    switch = _entity_id(hass, "switch", "_only_mop")
    sensor = _entity_id(hass, "binary_sensor", "_mop_installed")
    assert hass.states.get(switch).state == "unavailable"
    assert hass.states.get(sensor).state == "off"

    client.dps["138"] = True
    client.push()
    await hass.async_block_till_done()
    assert hass.states.get(switch).state == "off"
    assert hass.states.get(sensor).state == "on"
    await _call(hass, "switch", "turn_on", switch)
    await _call(hass, "switch", "turn_off", switch)
    assert client.sent == [{141: True}, {141: False}]


async def test_volume_does_not_change_the_rooms(
    hass: HomeAssistant, config_entry, fake_client
) -> None:
    """DP114 is the voice volume; it used to be taken for the number of rooms."""
    client = await _setup(hass, config_entry, fake_client)
    client.dps["114"] = 10
    client.push()
    await hass.async_block_till_done()
    vacuum = hass.data["vacuum"].get_entity(_entity_id(hass, "vacuum", "_vacuum"))
    assert [s.name for s in await vacuum.async_get_segments()] == [
        "Kitchen",
        "Living room",
        "Office",
    ]
