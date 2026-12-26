"""Config flow for Tuya Room Vacuum."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
import voluptuous as vol

from .client import DeviceError, probe
from .cloud import CloudError, fetch_map_files
from .const import (
    CLOUD_REGIONS,
    CONF_CLOUD_KEY,
    CONF_CLOUD_REGION,
    CONF_CLOUD_SECRET,
    CONF_DEVICE_ID,
    CONF_LOCAL_KEY,
    CONF_MAP_ID,
    CONF_MODEL,
    CONF_PROTOCOL_VERSION,
    CONF_SEGMENT_NAMES,
    DEFAULT_CLOUD_REGION,
    DEFAULT_NAME,
    DEFAULT_PROTOCOL_VERSION,
    DOMAIN,
    PROTOCOL_VERSIONS,
)

MULTILINE = TextSelector(TextSelectorConfig(multiline=True))


def _parse_map_id(value: Any) -> int | None:
    if value in (None, ""):
        return None
    return int(str(value).strip())


class TuyaRoomVacuumConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_DEVICE_ID].strip())
            self._abort_if_unique_id_configured()
            try:
                map_id = _parse_map_id(user_input.get(CONF_MAP_ID))
            except ValueError:
                errors[CONF_MAP_ID] = "invalid_map_id"
                map_id = None
            if not errors:
                try:
                    await self.hass.async_add_executor_job(
                        probe,
                        user_input[CONF_DEVICE_ID].strip(),
                        user_input[CONF_HOST].strip(),
                        user_input[CONF_LOCAL_KEY].strip(),
                        user_input[CONF_PROTOCOL_VERSION],
                    )
                except DeviceError as err:
                    errors["base"] = {
                        "914": "invalid_auth",
                        "status_refused": "status_refused",
                    }.get(str(err), "cannot_connect")
                except Exception:
                    errors["base"] = "cannot_connect"
            if not errors:
                return self.async_create_entry(
                    title=user_input[CONF_NAME],
                    data={
                        CONF_HOST: user_input[CONF_HOST].strip(),
                        CONF_DEVICE_ID: user_input[CONF_DEVICE_ID].strip(),
                        CONF_LOCAL_KEY: user_input[CONF_LOCAL_KEY].strip(),
                        CONF_PROTOCOL_VERSION: user_input[CONF_PROTOCOL_VERSION],
                        CONF_MAP_ID: map_id,
                    },
                    options={
                        CONF_MODEL: user_input.get(CONF_MODEL, "").strip(),
                        CONF_SEGMENT_NAMES: user_input.get(CONF_SEGMENT_NAMES, ""),
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=DEFAULT_NAME): str,
                vol.Required(CONF_HOST): str,
                vol.Required(CONF_DEVICE_ID): str,
                vol.Required(CONF_LOCAL_KEY): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.PASSWORD)
                ),
                vol.Required(
                    CONF_PROTOCOL_VERSION, default=DEFAULT_PROTOCOL_VERSION
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=PROTOCOL_VERSIONS, mode=SelectSelectorMode.DROPDOWN
                    )
                ),
                vol.Optional(CONF_MAP_ID): str,
                vol.Optional(CONF_MODEL): str,
                vol.Optional(CONF_SEGMENT_NAMES): MULTILINE,
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or {}),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> OptionsFlow:
        return TuyaRoomVacuumOptionsFlow()


class TuyaRoomVacuumOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self.config_entry
        if user_input is not None:
            try:
                map_id = _parse_map_id(user_input.get(CONF_MAP_ID))
            except ValueError:
                errors[CONF_MAP_ID] = "invalid_map_id"
                map_id = None
            key = (user_input.get(CONF_CLOUD_KEY) or "").strip()
            secret = (user_input.get(CONF_CLOUD_SECRET) or "").strip()
            region = user_input.get(CONF_CLOUD_REGION, DEFAULT_CLOUD_REGION)
            if not errors and (key or secret):
                if not (key and secret):
                    errors["base"] = "cloud_incomplete"
                else:
                    try:
                        await self.hass.async_add_executor_job(
                            fetch_map_files, region, key, secret, entry.data[CONF_DEVICE_ID]
                        )
                    except CloudError:
                        errors["base"] = "cloud_failed"
            if not errors:
                if map_id != entry.data.get(CONF_MAP_ID):
                    self.hass.config_entries.async_update_entry(
                        entry, data={**entry.data, CONF_MAP_ID: map_id}
                    )
                return self.async_create_entry(
                    data={
                        CONF_MODEL: (user_input.get(CONF_MODEL) or "").strip(),
                        CONF_SEGMENT_NAMES: user_input.get(CONF_SEGMENT_NAMES, ""),
                        CONF_CLOUD_REGION: region,
                        CONF_CLOUD_KEY: key,
                        CONF_CLOUD_SECRET: secret,
                    }
                )

        current = {
            CONF_MAP_ID: ""
            if entry.data.get(CONF_MAP_ID) is None
            else str(entry.data[CONF_MAP_ID]),
            CONF_MODEL: entry.options.get(CONF_MODEL, ""),
            CONF_SEGMENT_NAMES: entry.options.get(CONF_SEGMENT_NAMES, ""),
            CONF_CLOUD_REGION: entry.options.get(CONF_CLOUD_REGION, DEFAULT_CLOUD_REGION),
            CONF_CLOUD_KEY: entry.options.get(CONF_CLOUD_KEY, ""),
            CONF_CLOUD_SECRET: entry.options.get(CONF_CLOUD_SECRET, ""),
        }
        schema = vol.Schema(
            {
                vol.Optional(CONF_MAP_ID): str,
                vol.Optional(CONF_MODEL): str,
                vol.Optional(CONF_SEGMENT_NAMES): MULTILINE,
                vol.Optional(CONF_CLOUD_REGION, default=DEFAULT_CLOUD_REGION): SelectSelector(
                    SelectSelectorConfig(options=CLOUD_REGIONS, mode=SelectSelectorMode.DROPDOWN)
                ),
                vol.Optional(CONF_CLOUD_KEY): str,
                vol.Optional(CONF_CLOUD_SECRET): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.PASSWORD)
                ),
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or current),
            errors=errors,
        )
