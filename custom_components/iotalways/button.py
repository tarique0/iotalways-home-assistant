"""Dashboard push buttons."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_BUTTONS
from .coordinator import IoTAlwaysConfigEntry
from .entity import IoTAlwaysEntity, add_items


async def async_setup_entry(
    hass: HomeAssistant, entry: IoTAlwaysConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the push buttons."""
    add_items(entry, async_add_entities, CONF_BUTTONS, IoTAlwaysButton, lambda item: bool(item["mode"]))


class IoTAlwaysButton(IoTAlwaysEntity, ButtonEntity):
    """One push button. The device that reads it resets it."""

    async def async_press(self) -> None:
        """Press it."""
        await self.coordinator.async_press(self.number, True)
