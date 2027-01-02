"""Tuya Room Vacuum: local control of Tuya robot vacuums with room cleaning."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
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

STATUS_REFUSED_URL = "https://github.com/rascalhia/ha-tuya-room-vacuum#known-limitations"

PLATFORMS = [
    Platform.VACUUM,
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CAMERA,
    Platform.SELECT,
    Platform.SWITCH,
]


@dataclass
class RuntimeData:
    client: TuyaVacuumClient
    map: MapManager
    history: CleaningHistory


type TuyaRoomVacuumConfigEntry = ConfigEntry[RuntimeData]


def signal_update(entry_id: str) -> str:
    return f"{DOMAIN}_{entry_id}_update"


def _update_status_issue(
    hass: HomeAssistant, entry: TuyaRoomVacuumConfigEntry, refused: bool
) -> None:
    """Repair issue while the robot refuses to report its status."""
    issue_id = f"status_refused_{entry.entry_id}"
    if not refused:
        ir.async_delete_issue(hass, DOMAIN, issue_id)
        return
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="status_refused",
        translation_placeholders={"name": entry.title},
        learn_more_url=STATUS_REFUSED_URL,
    )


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
    def _fill_map_id() -> None:
        # The cloud map carries the same mapId the room command needs. Only fill an empty
        # value: the cloud copy may be older than what the robot reported.
        layout = map_manager.layout
        if entry.data.get(CONF_MAP_ID) is None and layout is not None and layout.map_id is not None:
            hass.config_entries.async_update_entry(
                entry, data={**entry.data, CONF_MAP_ID: layout.map_id}
            )

    _fill_map_id()  # map cached by a previous run
    # Connected before the platforms, so entities already see the ID when they update.
    entry.async_on_unload(async_dispatcher_connect(hass, signal, _fill_map_id))

    @callback
    def _on_update() -> None:
        # New mapId seen in a command (e.g. home remapped in the app) -> store it
        seen = client.last_map_id
        if seen is not None and seen != entry.data.get(CONF_MAP_ID):
            hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_MAP_ID: seen})
        map_manager.check_map_id(seen)
        history.async_update(client, map_manager)
        _update_status_issue(hass, entry, client.status_refused)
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
        else:
            _fill_map_id()  # the ID may have been cleared in the options

    entry.async_on_unload(entry.add_update_listener(_options_updated))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: TuyaRoomVacuumConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    await hass.async_add_executor_job(entry.runtime_data.client.stop)
    _update_status_issue(hass, entry, False)
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await Store(hass, 1, store_key(entry.entry_id)).async_remove()
    await Store(hass, 1, history_store_key(entry.entry_id)).async_remove()
