"""Event entity for tag scans."""

from __future__ import annotations

from typing import Any

from homeassistant.components.event import EventEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import NfcReaderI2cEntity
from .reader import NfcReaderManager


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the tag scan event entity."""

    manager: NfcReaderManager = entry.runtime_data.manager
    async_add_entities([TagScanEvent(manager, entry)])


class TagScanEvent(NfcReaderI2cEntity, EventEntity):
    """Fire an event for every handled tag scan."""

    _attr_translation_key = "tag_scan"
    _attr_event_types = ["scanned", "unknown_tag"]
    _attr_icon = "mdi:nfc"

    async def async_added_to_hass(self) -> None:
        """Register the scan callback."""

        await super().async_added_to_hass()
        self.manager.set_event_callback(self._handle_scan_event)

    async def async_will_remove_from_hass(self) -> None:
        """Unregister the scan callback."""

        self.manager.set_event_callback(None)
        await super().async_will_remove_from_hass()

    @callback
    def _handle_scan_event(self, event_type: str, data: dict[str, Any]) -> None:
        """Forward a manager event to Home Assistant."""

        self._trigger_event(event_type, data)
        self.async_write_ha_state()
