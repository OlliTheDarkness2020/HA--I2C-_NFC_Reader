"""NFC Reader (I2C) integration."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import (
    ConfigEntryNotReady,
    HomeAssistantError,
    ServiceValidationError,
)

from .const import (
    ATTR_LANGUAGE,
    ATTR_PATTERN,
    ATTR_TAG_ID,
    ATTR_TEXT,
    ATTR_TIMEOUT,
    ATTR_URI,
    DEFAULT_LANGUAGE,
    DEFAULT_WRITE_TIMEOUT,
    DOMAIN,
    PATTERN_OPTIONS,
    PATTERN_SUCCESS,
    SERVICE_BEEP,
    SERVICE_WRITE_TAG,
)
from .ndef_write import NdefWriteError
from .pn532 import Pn532Error
from .reader import NfcReaderManager
from .tag import InvalidUidError

PLATFORMS = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.EVENT,
    Platform.BUTTON,
]


@dataclass(slots=True)
class NfcReaderI2cRuntimeData:
    """Runtime data stored on the config entry."""

    manager: NfcReaderManager
    firmware: tuple[int, int, int, int]


NfcReaderI2cConfigEntry = ConfigEntry[NfcReaderI2cRuntimeData]


async def async_setup_entry(hass: HomeAssistant, entry: NfcReaderI2cConfigEntry) -> bool:
    """Set up the PN532 reader from a config entry."""

    manager = NfcReaderManager(hass, entry)
    try:
        firmware = await manager.async_initialize()
    except (OSError, Pn532Error) as err:
        raise ConfigEntryNotReady(f"Unable to initialize PN532: {err}") from err

    entry.runtime_data = NfcReaderI2cRuntimeData(manager=manager, firmware=firmware)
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


async def async_unload_entry(hass: HomeAssistant, entry: NfcReaderI2cConfigEntry) -> bool:
    """Unload the reader and stop polling."""

    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        await entry.runtime_data.manager.async_stop()
        _async_remove_entry(hass, entry.entry_id)
    return unload_ok


async def _async_update_listener(
    hass: HomeAssistant,
    entry: NfcReaderI2cConfigEntry,
) -> None:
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

    async def _async_handle_write_tag(call: ServiceCall) -> ServiceResponse:
        """Write a text and/or URI record on the placed tag."""

        managers = list(hass.data.get(DOMAIN, {}).values())
        if not managers:
            raise HomeAssistantError("No NFC reader is configured")

        text = call.data.get(ATTR_TEXT) or None
        uri = call.data.get(ATTR_URI) or None
        if text is None and uri is None:
            raise ServiceValidationError("Provide text, uri or both")

        results = await asyncio.gather(
            *(
                manager.async_write_tag(
                    text=text,
                    uri=uri,
                    language=str(call.data.get(ATTR_LANGUAGE, DEFAULT_LANGUAGE)),
                    tag_id=call.data.get(ATTR_TAG_ID) or None,
                    timeout=float(
                        call.data.get(ATTR_TIMEOUT, DEFAULT_WRITE_TIMEOUT)
                    ),
                )
                for manager in managers
            ),
            return_exceptions=True,
        )

        written = [result for result in results if isinstance(result, dict)]
        if written:
            return written[0]

        error = next(
            (result for result in results if isinstance(result, BaseException)),
            None,
        )
        if isinstance(error, (NdefWriteError, InvalidUidError)):
            raise ServiceValidationError(f"Invalid write request: {error}") from error
        code = getattr(error, "code", "write_failed")
        raise HomeAssistantError(f"Tag could not be written: {code}") from error

    hass.services.async_register(DOMAIN, SERVICE_BEEP, _async_handle_beep)
    hass.services.async_register(
        DOMAIN,
        SERVICE_WRITE_TAG,
        _async_handle_write_tag,
        supports_response=SupportsResponse.OPTIONAL,
    )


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
    for service in (SERVICE_BEEP, SERVICE_WRITE_TAG):
        if hass.services.has_service(DOMAIN, service):
            hass.services.async_remove(DOMAIN, service)
