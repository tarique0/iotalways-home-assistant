"""Dashboard settings with a list of choices."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_SETTINGS
from .coordinator import IoTAlwaysConfigEntry
from .entity import IoTAlwaysEntity, add_items


async def async_setup_entry(
    hass: HomeAssistant, entry: IoTAlwaysConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the drop-down settings."""
    add_items(entry, async_add_entities, CONF_SETTINGS, IoTAlwaysSelect, lambda item: item["type"] == "select")


class IoTAlwaysSelect(IoTAlwaysEntity, SelectEntity):
    """One drop-down."""

    @property
    def options(self) -> list[str]:
        """The choices."""
        return [option["label"] for option in (self.item or {}).get("options", [])]

    @property
    def current_option(self) -> str | None:
        """The choice that is set."""
        item = self.item or {}
        return next((o["label"] for o in item.get("options", []) if o["value"] == item.get("value")), None)

    async def async_select_option(self, option: str) -> None:
        """Change it."""
        value = next(o["value"] for o in (self.item or {})["options"] if o["label"] == option)
        await self.coordinator.async_change_setting(self.number, value)
