"""Dashboard settings that are a time of the day."""

from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_SETTINGS
from .coordinator import IoTAlwaysConfigEntry
from .entity import IoTAlwaysEntity, add_items


async def async_setup_entry(
    hass: HomeAssistant, entry: IoTAlwaysConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the time settings."""
    add_items(entry, async_add_entities, CONF_SETTINGS, IoTAlwaysTime, lambda item: item["type"] == "time")


class IoTAlwaysTime(IoTAlwaysEntity, TimeEntity):
    """One time, kept as minutes after midnight."""

    @property
    def native_value(self) -> time | None:
        """The time that is set."""
        value = (self.item or {}).get("value")
        return None if value is None else time(int(value) // 60 % 24, int(value) % 60)

    async def async_set_value(self, value: time) -> None:
        """Change it."""
        await self.coordinator.async_change_setting(self.number, value.hour * 60 + value.minute)
