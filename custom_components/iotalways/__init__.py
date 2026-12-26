"""IoTAlways: show Home Assistant on an IoTAlways dashboard and control it from there."""

from __future__ import annotations

from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import IoTAlwaysClient
from .const import PLATFORMS
from .coordinator import IoTAlwaysConfigEntry, IoTAlwaysCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: IoTAlwaysConfigEntry) -> bool:
    """Start one project."""
    client = IoTAlwaysClient(async_get_clientsession(hass), entry.data[CONF_API_KEY])
    coordinator = IoTAlwaysCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    coordinator.async_start()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: IoTAlwaysConfigEntry) -> bool:
    """Stop one project."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
