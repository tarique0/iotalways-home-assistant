"""Dashboard lights, and whether the project gets data."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_LIGHTS
from .coordinator import IoTAlwaysConfigEntry, IoTAlwaysCoordinator
from .entity import IoTAlwaysEntity, add_items


async def async_setup_entry(
    hass: HomeAssistant, entry: IoTAlwaysConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the lights."""
    async_add_entities([IoTAlwaysOnline(entry.runtime_data)])
    add_items(entry, async_add_entities, CONF_LIGHTS, IoTAlwaysLight)


class IoTAlwaysLight(IoTAlwaysEntity, BinarySensorEntity):
    """One light."""

    @property
    def is_on(self) -> bool:
        """Lit or not."""
        return bool((self.item or {}).get("state"))


class IoTAlwaysOnline(IoTAlwaysEntity, BinarySensorEntity):
    """On while the dashboard gets data."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: IoTAlwaysCoordinator) -> None:
        """There is one per project."""
        super().__init__(coordinator, "status", 1)

    @property
    def name(self) -> str:
        """Fixed name."""
        return "Receiving data"

    @property
    def available(self) -> bool:
        """Known as long as the website answers."""
        return self.coordinator.last_update_success

    @property
    def is_on(self) -> bool:
        """The dashboard got data lately."""
        return bool(self.coordinator.data.get("online"))
