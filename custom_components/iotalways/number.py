"""Dashboard settings that are numbers."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_SETTINGS
from .coordinator import IoTAlwaysConfigEntry
from .entity import IoTAlwaysEntity, add_items


async def async_setup_entry(
    hass: HomeAssistant, entry: IoTAlwaysConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the number settings."""
    add_items(
        entry, async_add_entities, CONF_SETTINGS, IoTAlwaysNumber, lambda item: item["type"] in ("number", "slider")
    )


class IoTAlwaysNumber(IoTAlwaysEntity, NumberEntity):
    """One number."""

    def _get(self, key: str, default: float) -> float:
        value = (self.item or {}).get(key)
        return default if value is None else float(value)

    @property
    def native_value(self) -> float | None:
        """The value of the setting."""
        value = (self.item or {}).get("value")
        return None if value is None else float(value)

    @property
    def native_min_value(self) -> float:
        """The lowest value."""
        return self._get("min", -1000000)

    @property
    def native_max_value(self) -> float:
        """The highest value."""
        return self._get("max", 1000000)

    @property
    def native_step(self) -> float:
        """The step; a setting without one takes any number."""
        return self._get("step", 0.01) or 0.01

    @property
    def native_unit_of_measurement(self) -> str | None:
        """The unit."""
        return (self.item or {}).get("unit") or None

    @property
    def mode(self) -> NumberMode:
        """A slider here when it is a slider there."""
        return NumberMode.SLIDER if (self.item or {}).get("type") == "slider" else NumberMode.BOX

    async def async_set_native_value(self, value: float) -> None:
        """Change it."""
        await self.coordinator.async_change_setting(self.number, value)
