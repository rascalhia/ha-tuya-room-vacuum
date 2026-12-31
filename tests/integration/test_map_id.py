"""The map ID is filled in from the cloud map when it is not known yet."""

from __future__ import annotations

import base64
import json
from unittest.mock import patch

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
import lz4.block
import pytest

from .conftest import DEVICE_ID

try:
    from pytest_homeassistant.common import MockConfigEntry
except ImportError:  # minimum supported Home Assistant, see requirements_test_min.txt
    from pytest_homeassistant_custom_component.common import MockConfigEntry

CLOUD_OPTIONS = {"cloud_region": "us", "cloud_key": "id", "cloud_secret": "secret"}


def _layout(map_id: int) -> dict:
    grid = bytes([1] * 50 + [2] * 50)
    return {
        "data": {
            "width": 10,
            "height": 10,
            "resolution": 0.05,
            "x_min": 0.0,
            "y_min": 0.0,
            "mapId": map_id,
            "map": base64.b64encode(lz4.block.compress(grid, store_size=False)).decode(),
        }
    }


@pytest.fixture
def cloud():
    """Cloud that serves map 77, for the options form and the map manager."""
    base = "custom_components.tuya_room_vacuum"
    files = (_layout(77), None)
    with (
        patch(f"{base}.map_manager.fetch_map_files", return_value=files) as fetch,
        patch(f"{base}.config_flow.fetch_map_files", return_value=files),
    ):
        yield fetch


def _entry(config_entry: MockConfigEntry, map_id: int | None, cloud: bool) -> MockConfigEntry:
    return MockConfigEntry(
        domain=config_entry.domain,
        title="Robot",
        unique_id=DEVICE_ID,
        data={**config_entry.data, "map_id": map_id},
        options={**config_entry.options, **(CLOUD_OPTIONS if cloud else {})},
    )


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)


async def _press_room_1(hass: HomeAssistant, client) -> dict:
    button = next(
        e.entity_id
        for e in er.async_get(hass).entities.values()
        if e.unique_id.endswith("_clean_room_1")
    )
    await hass.services.async_call("button", "press", {"entity_id": button}, blocking=True)
    payload = json.loads(base64.b64decode(client.sent[-1][127]))
    return payload["data"]["cmds"][0]["data"]


async def test_empty_id_is_filled_by_download(
    hass: HomeAssistant, config_entry, fake_client, cloud
) -> None:
    entry = _entry(config_entry, None, cloud=True)
    await _setup(hass, entry)
    assert entry.data["map_id"] == 77
    assert (await _press_room_1(hass, fake_client.instances[-1]))["mapId"] == 77


async def test_known_id_is_kept(hass: HomeAssistant, config_entry, fake_client, cloud) -> None:
    entry = _entry(config_entry, 42, cloud=True)
    await _setup(hass, entry)
    assert cloud.called
    assert entry.data["map_id"] == 42


async def test_robot_id_replaces_cloud_id(
    hass: HomeAssistant, config_entry, fake_client, cloud
) -> None:
    entry = _entry(config_entry, None, cloud=True)
    await _setup(hass, entry)
    fake_client.instances[-1].push(last_map_id=99)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.data["map_id"] == 99


async def test_adding_credentials_in_options_fills_id(
    hass: HomeAssistant, config_entry, fake_client, cloud
) -> None:
    entry = _entry(config_entry, None, cloud=False)
    await _setup(hass, entry)
    assert entry.data["map_id"] is None

    flow = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(flow["flow_id"], CLOUD_OPTIONS)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.data["map_id"] == 77


async def test_cached_map_fills_id(hass: HomeAssistant, config_entry, fake_client, cloud) -> None:
    """Updating from 0.6.2 with the map on disk needs no new download."""
    entry = _entry(config_entry, 42, cloud=True)
    await _setup(hass, entry)
    cloud.reset_mock()

    # Cleared by hand, without any other option changing
    hass.config_entries.async_update_entry(entry, data={**entry.data, "map_id": None})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.data["map_id"] == 77

    assert await hass.config_entries.async_unload(entry.entry_id)
    hass.config_entries.async_update_entry(entry, data={**entry.data, "map_id": None})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.data["map_id"] == 77
    assert not cloud.called
