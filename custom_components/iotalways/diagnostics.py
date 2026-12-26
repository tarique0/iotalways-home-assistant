"""Data for a problem report, without the API key."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import IoTAlwaysConfigEntry


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: IoTAlwaysConfigEntry) -> dict[str, Any]:
    """Return the choices and the last answer of the website."""
    return {"options": dict(entry.options), "dashboard": entry.runtime_data.data}
