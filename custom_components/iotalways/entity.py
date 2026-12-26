"""What all IoTAlways entities have in common."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import BASE_URL, DOMAIN
from .coordinator import IoTAlwaysConfigEntry, IoTAlwaysCoordinator


class IoTAlwaysEntity(CoordinatorEntity[IoTAlwaysCoordinator]):
    """One field, light, button or setting of the dashboard."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: IoTAlwaysCoordinator, kind: str, number: int) -> None:
        """Remember which item this is."""
        super().__init__(coordinator)
        self.kind = kind
        self.number = number
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{kind}_{number}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="IoTAlways",
            model="Dashboard",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=f"{BASE_URL}/client",
        )

    @property
    def item(self) -> dict[str, Any] | None:
        """The item as the dashboard shows it now, or None when it was switched off there."""
        for item in self.coordinator.data.get(self.kind, []):
            if item["n"] == self.number:
                return item
        return None

    @property
    def available(self) -> bool:
        """An item that was switched off on the dashboard is not available."""
        return super().available and self.item is not None

    @property
    def name(self) -> str:
        """The name from the dashboard."""
        return (self.item or {}).get("label") or f"{self.kind[:-1].capitalize()} {self.number}"


@callback
def add_items(
    entry: IoTAlwaysConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
    kind: str,
    make: Callable[[IoTAlwaysCoordinator, str, int], IoTAlwaysEntity],
    wanted: Callable[[dict[str, Any]], bool] = lambda item: True,
) -> None:
    """Make an entity for each item that Home Assistant does not feed itself, also for later ones."""
    coordinator = entry.runtime_data
    known: set[int] = set()

    @callback
    def look() -> None:
        new = [
            item["n"]
            for item in coordinator.data.get(kind, [])
            if item["n"] not in known and item["n"] not in coordinator.map[kind] and wanted(item)
        ]
        known.update(new)
        if new:
            async_add_entities(make(coordinator, kind, number) for number in new)

    look()
    entry.async_on_unload(coordinator.async_add_listener(look))
