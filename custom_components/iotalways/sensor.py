"""Dashboard fields that other devices send, such as an ESP8266."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_FIELDS
from .coordinator import IoTAlwaysConfigEntry
from .entity import IoTAlwaysEntity, add_items

CLASS_BY_UNIT = {
    "°C": SensorDeviceClass.TEMPERATURE,
    "°F": SensorDeviceClass.TEMPERATURE,
    "V": SensorDeviceClass.VOLTAGE,
    "mV": SensorDeviceClass.VOLTAGE,
    "A": SensorDeviceClass.CURRENT,
    "mA": SensorDeviceClass.CURRENT,
    "W": SensorDeviceClass.POWER,
    "kW": SensorDeviceClass.POWER,
    "Wh": SensorDeviceClass.ENERGY,
    "kWh": SensorDeviceClass.ENERGY,
    "Hz": SensorDeviceClass.FREQUENCY,
    "hPa": SensorDeviceClass.PRESSURE,
    "dBm": SensorDeviceClass.SIGNAL_STRENGTH,
}


async def async_setup_entry(
    hass: HomeAssistant, entry: IoTAlwaysConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the fields."""
    add_items(entry, async_add_entities, CONF_FIELDS, IoTAlwaysField)


class IoTAlwaysField(IoTAlwaysEntity, SensorEntity):
    """One field."""

    @property
    def _is_number(self) -> bool:
        return isinstance(self.native_value, float)

    @property
    def native_value(self) -> float | str | None:
        """The last value."""
        value = (self.item or {}).get("value")
        if value is None or value == "":
            return None
        try:
            return float(value)
        except ValueError:
            return str(value)

    @property
    def native_unit_of_measurement(self) -> str | None:
        """The unit; a text has none."""
        return ((self.item or {}).get("unit") or None) if self._is_number else None

    @property
    def device_class(self) -> SensorDeviceClass | None:
        """The kind of value, from its unit."""
        return CLASS_BY_UNIT.get(self.native_unit_of_measurement or "")

    @property
    def state_class(self) -> SensorStateClass | None:
        """Numbers get a history graph."""
        if not self._is_number:
            return None
        if self.device_class is SensorDeviceClass.ENERGY:
            return SensorStateClass.TOTAL
        return SensorStateClass.MEASUREMENT
