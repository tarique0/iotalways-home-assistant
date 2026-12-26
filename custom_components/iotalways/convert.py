"""Translate between Home Assistant states and dashboard values."""

from __future__ import annotations

import math
from typing import Any

from homeassistant.const import (
    ATTR_FRIENDLY_NAME,
    ATTR_UNIT_OF_MEASUREMENT,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant, State

from .const import CONF_BUTTONS, CONF_FIELDS, CONF_SETTINGS, PUSH_DOMAINS

# States that count as "on", next to the plain "on".
ON_STATES = {"on", "open", "opening", "home", "unlocked", "playing", "true"}


def usable(state: State | None) -> bool:
    """Tell whether the entity has a real state now."""
    return state is not None and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN, "")


def is_on(state: State) -> bool:
    """On or off, for a light or an on/off button."""
    if state.domain == "climate":
        return state.state != "off"
    return state.state in ON_STATES


def _number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def field_value(state: State | None) -> float | int | str | None:
    """Value for a dashboard field, or None when there is nothing to send."""
    if not usable(state):
        return None
    if state.domain == "climate":
        return _number(state.attributes.get("current_temperature"))
    if state.domain == "weather":
        return _number(state.attributes.get("temperature"))
    if state.domain == "binary_sensor":
        return int(is_on(state))
    number = _number(state.state)
    if number is not None:
        return round(number, 4)
    return state.state[:32]


def select_options(state: State) -> list[str]:
    """Choices of a select entity, as the dashboard can show them: 20 at most, no comma or =."""
    return [
        str(o).replace(",", " ").replace("=", " ").strip()[:30] or "-" for o in state.attributes.get("options", [])[:20]
    ]


def setting_value(state: State | None) -> float | None:
    """Value for a dashboard setting. A choice is sent as its position in the list."""
    if not usable(state):
        return None
    if state.domain == "climate":
        return _number(state.attributes.get("temperature"))
    if state.domain in ("select", "input_select"):
        options = state.attributes.get("options", [])[:20]
        return float(options.index(state.state)) if state.state in options else None
    return _number(state.state)


def describe(hass: HomeAssistant, kind: str, entity_id: str) -> dict[str, Any]:
    """Name, unit and limits that the dashboard should show for an entity."""
    state = hass.states.get(entity_id)
    attributes = state.attributes if state else {}
    item: dict[str, Any] = {
        "label": str(attributes.get(ATTR_FRIENDLY_NAME) or entity_id.split(".")[1].replace("_", " "))[:60]
    }
    domain = entity_id.split(".")[0]
    temperature = domain in ("climate", "weather")
    unit = hass.config.units.temperature_unit if temperature else attributes.get(ATTR_UNIT_OF_MEASUREMENT)
    if kind == CONF_FIELDS:
        item["unit"] = str(unit or "")
    elif kind == CONF_BUTTONS:
        item["push"] = domain in PUSH_DOMAINS
    elif kind == CONF_SETTINGS:
        if domain in ("select", "input_select"):
            item.update(type="select", unit="", options=",".join(select_options(state)) if state else "")
        else:
            low, high, step = (
                ("min_temp", "max_temp", "target_temp_step") if domain == "climate" else ("min", "max", "step")
            )
            item.update(
                type="slider",
                unit=str(unit or ""),
                min=_number(attributes.get(low)),
                max=_number(attributes.get(high)),
                step=_number(attributes.get(step)) or (0.5 if domain == "climate" else 1),
            )
            if item["min"] is None or item["max"] is None:
                item["type"] = "number"
    return item
