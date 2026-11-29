"""NFC Reader (I2C) integration."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.exceptions import ConfigEntryNotReady, ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .const import (
    ATTR_DRY_RUN,
    ATTR_ENTRY_ID,
    ATTR_FORCE,
    ATTR_LANGUAGE,
    ATTR_PATTERN,
    ATTR_TEXT,
    ATTR_TIMEOUT,
    ATTR_URI,
    CONF_TAG_ID,
    DEFAULT_WRITE_TIMEOUT,
    DOMAIN,
    MAX_WRITE_TIMEOUT,
    MIN_WRITE_TIMEOUT,
    PATTERN_OPTIONS,
    PATTERN_SUCCESS,
    SERVICE_BEEP,
    SERVICE_WRITE_TAG,
)
from .ndef_write import NdefWriteError
from .pn532 import Pn532Error
from .reader import NfcReaderManager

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


WRITE_TAG_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_TAG_ID): vol.All(cv.string, vol.Length(min=1)),
        vol.Optional(ATTR_TEXT): vol.All(cv.string, vol.Length(min=1)),
        vol.Optional(ATTR_URI): vol.All(cv.string, vol.Length(min=1)),
        vol.Optional(ATTR_LANGUAGE, default="en"): vol.All(
            cv.string,
            vol.Length(min=1, max=63),
        ),
        vol.Optional(ATTR_TIMEOUT, default=DEFAULT_WRITE_TIMEOUT): vol.All(
            vol.Coerce(float),
            vol.Range(min=MIN_WRITE_TIMEOUT, max=MAX_WRITE_TIMEOUT),
        ),
        vol.Optional(ATTR_DRY_RUN, default=False): cv.boolean,
        vol.Optional(ATTR_FORCE, default=False): cv.boolean,
        vol.Optional(ATTR_ENTRY_ID): vol.All(cv.string, vol.Length(min=1)),
    }
)


async def _async_require_admin(hass: HomeAssistant, call: ServiceCall) -> None:
    """Require an administrator for user-initiated write calls."""

    if call.context.user_id is None:
        return
    user = await hass.auth.async_get_user(call.context.user_id)
    if user is None or not user.is_admin:
        raise ServiceValidationError(
            "Administrator privileges are required to write NFC tags",
            translation_domain=DOMAIN,
            translation_key="admin_required",
        )


def _async_write_error(err: NdefWriteError) -> ServiceValidationError:
    """Convert a write failure into a translated service error."""

    return ServiceValidationError(
        str(err),
        translation_domain=DOMAIN,
        translation_key=err.code,
        translation_placeholders={
            "tag_id": err.tag_id or "",
            "pages_written": str(err.pages_written),
        },
    )


def _async_register_services(hass: HomeAssistant) -> None:
    """Register the integration services once."""

    if not hass.services.has_service(DOMAIN, SERVICE_BEEP):

        async def _async_handle_beep(call: ServiceCall) -> None:
            pattern = str(call.data.get(ATTR_PATTERN, PATTERN_SUCCESS))
            if pattern not in PATTERN_OPTIONS:
                pattern = PATTERN_SUCCESS
            for manager in list(hass.data.get(DOMAIN, {}).values()):
                await manager.async_play_feedback(pattern)

        hass.services.async_register(DOMAIN, SERVICE_BEEP, _async_handle_beep)

    if not hass.services.has_service(DOMAIN, SERVICE_WRITE_TAG):

        async def _async_handle_write_tag(call: ServiceCall) -> dict[str, Any]:
            await _async_require_admin(hass, call)

            managers: dict[str, NfcReaderManager] = hass.data.get(DOMAIN, {})
            entry_id = call.data.get(ATTR_ENTRY_ID)
            if entry_id is not None:
                manager = managers.get(str(entry_id))
                if manager is None:
                    raise ServiceValidationError(
                        "Unknown NFC reader entry",
                        translation_domain=DOMAIN,
                        translation_key="entry_not_found",
                    )
            elif len(managers) == 1:
                manager = next(iter(managers.values()))
            elif not managers:
                raise ServiceValidationError(
                    "No NFC reader is loaded",
                    translation_domain=DOMAIN,
                    translation_key="no_reader",
                )
            else:
                raise ServiceValidationError(
                    "entry_id is required when several readers are loaded",
                    translation_domain=DOMAIN,
                    translation_key="entry_id_required",
                )

            text = call.data.get(ATTR_TEXT)
            uri = call.data.get(ATTR_URI)
            if (text is None) == (uri is None):
                raise ServiceValidationError(
                    "Provide exactly one of text or uri",
                    translation_domain=DOMAIN,
                    translation_key="payload_ambiguous",
                )

            try:
                return await manager.async_write_tag(
                    tag_id=str(call.data[CONF_TAG_ID]),
                    text=text,
                    uri=uri,
                    language=str(call.data[ATTR_LANGUAGE]),
                    timeout=float(call.data[ATTR_TIMEOUT]),
                    dry_run=bool(call.data[ATTR_DRY_RUN]),
                    force=bool(call.data[ATTR_FORCE]),
                )
            except NdefWriteError as err:
                raise _async_write_error(err) from err

        hass.services.async_register(
            DOMAIN,
            SERVICE_WRITE_TAG,
            _async_handle_write_tag,
            schema=WRITE_TAG_SCHEMA,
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
