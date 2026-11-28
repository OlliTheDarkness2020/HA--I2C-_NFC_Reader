"""Diagnostics support for the NFC Reader (I2C)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONF_ENABLED, CONF_NDEF_FILTER, SUBTYPE_MAPPING

if TYPE_CHECKING:
    from .reader import NfcReaderManager

TO_REDACT: Final = {
    "actions",
    "ndef_filter",
    "uid",
    "tag_id",
    "uid_bytes",
    "unique_id",
    "title",
    "last_mapping",
    "recent_uids",
    "text",
    "uri",
    "raw_hex",
    "payload_hex",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""

    manager: NfcReaderManager = entry.runtime_data.manager
    runtime = entry.runtime_data
    last_scan = manager.last_scan

    mappings = []
    for subentry in entry.get_subentries_of_type(SUBTYPE_MAPPING):
        mappings.append(
            {
                "unique_id": subentry.unique_id,
                "title": subentry.title,
                "enabled": subentry.data.get(CONF_ENABLED, True),
                "ndef_filter": subentry.data.get(CONF_NDEF_FILTER, ""),
                "actions": subentry.data.get("actions", []),
            }
        )

    payload = {
        "entry": {
            "data": dict(entry.data),
            "options": dict(entry.options),
        },
        "firmware": {
            "raw": list(runtime.firmware),
            "version": manager.firmware_version,
        },
        "connected": manager.connected,
        "last_mapping": manager.last_mapping,
        "last_scan": last_scan.as_dict(include_raw=True) if last_scan else None,
        "recent_uids": manager.recent_uids,
        "mappings": mappings,
    }
    return async_redact_data(payload, TO_REDACT)
