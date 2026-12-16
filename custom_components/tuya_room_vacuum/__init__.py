"""Tuya Room Vacuum: local control of Tuya robot vacuums with room cleaning."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send

from .client import TuyaVacuumClient
from .const import (
    CONF_DEVICE_ID,
    CONF_LOCAL_KEY,
    CONF_MAP_ID,
    CONF_PROTOCOL_VERSION,
    DEFAULT_PROTOCOL_VERSION,
    DOMAIN,
)

PLATFORMS = [Platform.VACUUM, Platform.SENSOR, Platform.BUTTON]

type TuyaRoomVacuumConfigEntry = ConfigEntry[TuyaVacuumClient]


def signal_update(entry_id: str) -> str:
    return f"{DOMAIN}_{entry_id}_update"


async def async_setup_entry(hass: HomeAssistant, entry: TuyaRoomVacuumConfigEntry) -> bool:
    client = TuyaVacuumClient(
        entry.data[CONF_DEVICE_ID],
        entry.data[CONF_HOST],
        entry.data[CONF_LOCAL_KEY],
        entry.data.get(CONF_PROTOCOL_VERSION, DEFAULT_PROTOCOL_VERSION),
    )
    entry.runtime_data = client
    signal = signal_update(entry.entry_id)

    @callback
    def _on_update() -> None:
        # New mapId seen in a command (e.g. home remapped in the app) -> store it
        seen = client.last_map_id
        if seen is not None and seen != entry.data.get(CONF_MAP_ID):
            hass.config_entries.async_update_entry(
                entry, data={**entry.data, CONF_MAP_ID: seen}
            )
        async_dispatcher_send(hass, signal)

    def _notify() -> None:
        hass.loop.call_soon_threadsafe(_on_update)

    client.start(_notify)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    options_snapshot = dict(entry.options)

    async def _options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
        # Reload only when options change (not when the stored mapId is updated).
        if dict(entry.options) != options_snapshot:
            await hass.config_entries.async_reload(entry.entry_id)

    entry.async_on_unload(entry.add_update_listener(_options_updated))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: TuyaRoomVacuumConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    await hass.async_add_executor_job(entry.runtime_data.stop)
    return unloaded
