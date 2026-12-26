"""Dashboard on/off buttons and on/off settings."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_BUTTONS, CONF_SETTINGS
from .coordinator import IoTAlwaysConfigEntry
from .entity import IoTAlwaysEntity, add_items


async def async_setup_entry(
    hass: HomeAssistant, entry: IoTAlwaysConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the buttons and settings that are on or off."""
    add_items(entry, async_add_entities, CONF_BUTTONS, IoTAlwaysSwitch, lambda item: not item["mode"])
    add_items(entry, async_add_entities, CONF_SETTINGS, IoTAlwaysToggle, lambda item: item["type"] == "toggle")


class IoTAlwaysSwitch(IoTAlwaysEntity, SwitchEntity):
    """One on/off button."""

    @property
    def is_on(self) -> bool:
        """Pressed or not."""
        return bool((self.item or {}).get("state"))

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Switch on."""
        await self.coordinator.async_press(self.number, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Switch off."""
        await self.coordinator.async_press(self.number, False)


class IoTAlwaysToggle(IoTAlwaysEntity, SwitchEntity):
    """One on/off setting."""

    @property
    def is_on(self) -> bool:
        """The value of the setting."""
        return bool((self.item or {}).get("value"))

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Switch on."""
        await self.coordinator.async_change_setting(self.number, 1)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Switch off."""
        await self.coordinator.async_change_setting(self.number, 0)
