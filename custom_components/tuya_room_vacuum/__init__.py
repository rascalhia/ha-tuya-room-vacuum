"""Tuya Room Vacuum: local control of Tuya robot vacuums with room cleaning."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.storage import Store

from .client import TuyaVacuumClient
from .const import (
    CONF_DEVICE_ID,
    CONF_LOCAL_KEY,
    CONF_MAP_ID,
    CONF_PROTOCOL_VERSION,
    DEFAULT_PROTOCOL_VERSION,
    DOMAIN,
)
from .history_store import CleaningHistory, history_store_key
from .map_manager import MapManager, store_key

PLATFORMS = [Platform.VACUUM, Platform.SENSOR, Platform.BUTTON, Platform.CAMERA]


@dataclass
class RuntimeData:
    client: TuyaVacuumClient
    map: MapManager
    history: CleaningHistory


type TuyaRoomVacuumConfigEntry = ConfigEntry[RuntimeData]


def signal_update(entry_id: str) -> str:
    return f"{DOMAIN}_{entry_id}_update"


async def async_setup_entry(hass: HomeAssistant, entry: TuyaRoomVacuumConfigEntry) -> bool:
    client = TuyaVacuumClient(
        entry.data[CONF_DEVICE_ID],
        entry.data[CONF_HOST],
        entry.data[CONF_LOCAL_KEY],
        entry.data.get(CONF_PROTOCOL_VERSION, DEFAULT_PROTOCOL_VERSION),
    )
    signal = signal_update(entry.entry_id)
    map_manager = MapManager(hass, entry, signal)
    await map_manager.async_load()
    history = CleaningHistory(hass, entry.entry_id)
    await history.async_load()
    entry.runtime_data = RuntimeData(client, map_manager, history)

    @callback
    def _on_update() -> None:
        # New mapId seen in a command (e.g. home remapped in the app) -> store it
        seen = client.last_map_id
        if seen is not None and seen != entry.data.get(CONF_MAP_ID):
            hass.config_entries.async_update_entry(
                entry, data={**entry.data, CONF_MAP_ID: seen}
            )
        map_manager.check_map_id(seen)
        history.async_update(client, map_manager)
        async_dispatcher_send(hass, signal)

    def _notify() -> None:
        hass.loop.call_soon_threadsafe(_on_update)

    client.start(_notify)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    if map_manager.layout is None and map_manager.cloud_configured:
        entry.async_create_background_task(
            hass, map_manager.async_try_refresh(), "tuya_room_vacuum_initial_map"
        )

    options_snapshot = dict(entry.options)

    async def _options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
        # Reload only when options change (not when the stored mapId is updated).
        if dict(entry.options) != options_snapshot:
            await hass.config_entries.async_reload(entry.entry_id)

    entry.async_on_unload(entry.add_update_listener(_options_updated))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: TuyaRoomVacuumConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    await hass.async_add_executor_job(entry.runtime_data.client.stop)
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await Store(hass, 1, store_key(entry.entry_id)).async_remove()
    await Store(hass, 1, history_store_key(entry.entry_id)).async_remove()
