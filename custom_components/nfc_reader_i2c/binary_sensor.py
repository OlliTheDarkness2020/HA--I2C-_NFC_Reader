"""Connectivity sensor for the PN532 reader."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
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
    """Set up the reader connectivity sensor."""

    manager: NfcReaderManager = entry.runtime_data.manager
    async_add_entities([ReaderConnectivitySensor(manager, entry)])


class ReaderConnectivitySensor(NfcReaderI2cEntity, BinarySensorEntity):
    """Report whether the PN532 is currently reachable."""

    _attr_translation_key = "reader"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    @property
    def available(self) -> bool:
        """Connectivity is useful even when it is off."""

        return True

    @property
    def is_on(self) -> bool:
        """Return the current connection state."""

        return self.manager.connected
