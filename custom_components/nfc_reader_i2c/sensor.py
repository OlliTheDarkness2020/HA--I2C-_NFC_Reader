"""Sensor showing the last scanned tag."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import NfcReaderI2cEntity
from .reader import NfcReaderManager


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the last-tag sensor."""

    manager: NfcReaderManager = entry.runtime_data.manager
    async_add_entities([LastTagSensor(manager, entry)])


class LastTagSensor(NfcReaderI2cEntity, SensorEntity):
    """Expose the last tag and its NDEF contents."""

    _attr_translation_key = "last_tag"
    _attr_icon = "mdi:nfc"

    @property
    def available(self) -> bool:
        """Keep the last scan visible while the reader is offline."""

        return True

    @property
    def native_value(self) -> str | None:
        """Return the last tag UID."""

        scan = self.manager.last_scan
        return scan.uid if scan is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return chip and NDEF details."""

        scan = self.manager.last_scan
        if scan is None:
            return {}

        ndef = scan.ndef
        attributes: dict[str, Any] = {
            "tag_id": ":".join(
                scan.uid[index : index + 2]
                for index in range(0, len(scan.uid), 2)
            ),
            "tag_type": scan.tag_type,
            "atqa": f"0x{scan.atqa:04X}",
            "sak": f"0x{scan.sak:02X}",
            "scanned_at": scan.timestamp.isoformat(),
            "mapping": self.manager.last_mapping,
            "ndef_text": ndef.text if ndef else None,
            "ndef_uri": ndef.uri if ndef else None,
            "ndef_size": ndef.size if ndef else 0,
            "ndef_error": ndef.error if ndef else None,
            "ndef_records": [record.as_dict() for record in ndef.records] if ndef else [],
        }

        if self.manager.options.debug:
            attributes["debug"] = True
            attributes["uid_bytes"] = scan.uid_bytes.hex().upper()
            attributes["ndef_raw"] = ndef.raw.hex().upper() if ndef else None

        return attributes
