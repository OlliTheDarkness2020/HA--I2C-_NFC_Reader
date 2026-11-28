"""Button for testing the feedback signal."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import PATTERN_SUCCESS
from .entity import NfcReaderI2cEntity
from .reader import NfcReaderManager


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the feedback test button."""

    manager: NfcReaderManager = entry.runtime_data.manager
    async_add_entities([BeepTestButton(manager, entry)])


class BeepTestButton(NfcReaderI2cEntity, ButtonEntity):
    """Play the success feedback pattern on demand."""

    _attr_translation_key = "beep_test"
    _attr_icon = "mdi:bullhorn"
    _attr_entity_category = EntityCategory.CONFIG

    async def async_press(self) -> None:
        """Play the success pattern."""

        await self.manager.async_play_feedback(PATTERN_SUCCESS)
