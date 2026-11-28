"""NFC Reader (I2C) integration."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ConfigEntryNotReady

from .const import (
    ATTR_PATTERN,
    DEFAULT_TITLE,
    DOMAIN,
    PATTERN_OPTIONS,
    PATTERN_SUCCESS,
    SERVICE_BEEP,
)
from .pn532 import Pn532Error
from .reader import NfcReaderManager

PLATFORMS = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.EVENT,
    Platform.BUTTON,
]


@dataclass(slots=True)
class HomeAssyNfcRuntimeData:
    """Runtime data stored on the config entry."""

    manager: NfcReaderManager
    firmware: tuple[int, int, int, int]


HomeAssyNfcConfigEntry = ConfigEntry[HomeAssyNfcRuntimeData]


async def async_setup_entry(hass: HomeAssistant, entry: HomeAssyNfcConfigEntry) -> bool:
    """Set up the PN532 reader from a config entry."""

    # Rename entries created before the integration was renamed. User-chosen
    # titles are left untouched.
    if entry.title in {"PN532 NFC Reader", "HomeAssy NFC Reader"}:
        hass.config_entries.async_update_entry(entry, title=DEFAULT_TITLE)

    manager = NfcReaderManager(hass, entry)
    try:
        firmware = await manager.async_initialize()
    except (OSError, Pn532Error) as err:
        raise ConfigEntryNotReady(f"Unable to initialize PN532: {err}") from err

    entry.runtime_data = HomeAssyNfcRuntimeData(manager=manager, firmware=firmware)
    await manager.async_start()

    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = manager
    _async_register_services(hass)
    entry.async_on_unload(lambda: _async_remove_entry(hass, entry.entry_id))

    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except Exception:
        await manager.async_stop()
        _async_remove_entry(hass, entry.entry_id)
        raise

    return True


async def async_unload_entry(hass: HomeAssistant, entry: HomeAssyNfcConfigEntry) -> bool:
    """Unload the reader and stop polling."""

    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        await entry.runtime_data.manager.async_stop()
        _async_remove_entry(hass, entry.entry_id)
    return unload_ok


@callback
def _async_update_listener(hass: HomeAssistant, entry: HomeAssyNfcConfigEntry) -> None:
    """Apply changed options without a reload."""

    entry.runtime_data.manager.async_apply_options(entry.options)


def _async_register_services(hass: HomeAssistant) -> None:
    """Register the integration service once."""

    if hass.services.has_service(DOMAIN, SERVICE_BEEP):
        return

    async def _async_handle_beep(call: ServiceCall) -> None:
        pattern = str(call.data.get(ATTR_PATTERN, PATTERN_SUCCESS))
        if pattern not in PATTERN_OPTIONS:
            pattern = PATTERN_SUCCESS
        for manager in list(hass.data.get(DOMAIN, {}).values()):
            await manager.async_play_feedback(pattern)

    hass.services.async_register(DOMAIN, SERVICE_BEEP, _async_handle_beep)


@callback
def _async_remove_entry(hass: HomeAssistant, entry_id: str) -> None:
    """Remove runtime data and the service when the last entry is gone."""

    managers = hass.data.get(DOMAIN)
    if not managers:
        return
    managers.pop(entry_id, None)
    if managers:
        return

    hass.data.pop(DOMAIN, None)
    if hass.services.has_service(DOMAIN, SERVICE_BEEP):
        hass.services.async_remove(DOMAIN, SERVICE_BEEP)
