"""Shared entity base for the NFC Reader (I2C)."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, MANUFACTURER, MODEL
from .reader import NfcReaderManager


class NfcReaderI2cEntity(Entity):
    """Base entity bound to the PN532 device."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, manager: NfcReaderManager, entry: ConfigEntry) -> None:
        """Initialize the entity."""

        self.manager = manager
        self._attr_unique_id = f"{entry.entry_id}_{self._attr_translation_key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            manufacturer=MANUFACTURER,
            model=MODEL,
            name=entry.title,
            sw_version=manager.firmware_version,
        )

    @property
    def available(self) -> bool:
        """Return whether the reader is connected."""

        return self.manager.connected

    async def async_added_to_hass(self) -> None:
        """Register for manager updates."""

        await super().async_added_to_hass()
        self.async_on_remove(
            self.manager.async_add_listener(self.async_write_ha_state)
        )
