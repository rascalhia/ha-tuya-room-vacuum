"""Config and options flow."""

from __future__ import annotations

from unittest.mock import patch

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.tuya_room_vacuum.client import DeviceError
from custom_components.tuya_room_vacuum.const import DOMAIN

from .conftest import DEVICE_ID

USER_INPUT = {
    "name": "Robot",
    "host": "192.0.2.10",
    "device_id": DEVICE_ID,
    "local_key": "0123456789abcdef",
    "protocol_version": "3.3",
    "map_id": "42",
    "segment_names": "1=Kitchen",
}
PROBE = "custom_components.tuya_room_vacuum.config_flow.probe"


async def _start(hass: HomeAssistant):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    return result


async def test_user_flow_success(hass: HomeAssistant, fake_client) -> None:
    result = await _start(hass)
    with patch(PROBE, return_value={"105": "fullcharge"}):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Robot"
    assert result["data"]["map_id"] == 42
    assert result["options"]["segment_names"] == "1=Kitchen"


async def test_user_flow_invalid_key(hass: HomeAssistant) -> None:
    result = await _start(hass)
    with patch(PROBE, side_effect=DeviceError("914")):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_user_flow_cannot_connect(hass: HomeAssistant) -> None:
    result = await _start(hass)
    with patch(PROBE, side_effect=DeviceError("901")):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["errors"] == {"base": "cannot_connect"}


async def test_user_flow_invalid_map_id(hass: HomeAssistant) -> None:
    result = await _start(hass)
    with patch(PROBE, return_value={}):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {**USER_INPUT, "map_id": "abc"}
        )
    assert result["errors"] == {"map_id": "invalid_map_id"}


async def test_options_cloud_incomplete(hass: HomeAssistant, config_entry, fake_client) -> None:
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"cloud_region": "us", "cloud_key": "only-the-id"}
    )
    assert result["errors"] == {"base": "cloud_incomplete"}

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"cloud_region": "us", "segment_names": "1=Kitchen\n2=Hall"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert config_entry.options["segment_names"] == "1=Kitchen\n2=Hall"
