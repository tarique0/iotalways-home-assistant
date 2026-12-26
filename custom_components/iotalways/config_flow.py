"""Set up IoTAlways with a few clicks."""

from __future__ import annotations

import hashlib
import logging
import re
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlowWithReload
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import IoTAlwaysAuthError, IoTAlwaysClient, IoTAlwaysError
from .const import (
    CONF_BUTTONS,
    CONF_CHECK_EVERY,
    CONF_FIELDS,
    CONF_LIGHTS,
    CONF_NAME_ITEMS,
    CONF_SEND_EVERY,
    CONF_SETTINGS,
    DEFAULT_CHECK_EVERY,
    DEFAULT_SEND_EVERY,
    DOMAIN,
    DOMAINS,
    SLOTS,
)
from .convert import describe

_LOGGER = logging.getLogger(__name__)

KEY_SCHEMA = vol.Schema({vol.Required(CONF_API_KEY): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))})
UNNAMED = re.compile(r"^(field|light|button|setting|label|l|f)?\s*\d*$", re.IGNORECASE)


def own_entities(hass: HomeAssistant) -> list[str]:
    """Entities of this integration: sending them back would go round in a circle."""
    return [e.entity_id for e in er.async_get(hass).entities.values() if e.platform == DOMAIN]


def pick_schema(hass: HomeAssistant, chosen: Mapping[str, Mapping[str, str]], name_items: bool) -> vol.Schema:
    """Four lists: values, lights, buttons and settings."""
    skip = own_entities(hass)
    schema: dict[Any, Any] = {}
    for kind in SLOTS:
        schema[vol.Optional(kind, default=list(chosen.get(kind, {}).values()))] = EntitySelector(
            EntitySelectorConfig(domain=DOMAINS[kind], multiple=True, exclude_entities=skip)
        )
    schema[vol.Required(CONF_NAME_ITEMS, default=name_items)] = BooleanSelector()
    return vol.Schema(schema)


def is_unused(kind: str, item: Mapping[str, Any]) -> bool:
    """Tell whether an item still has its first name and, for a field, never got a value."""
    if not UNNAMED.match(str(item.get("label", "")).strip()):
        return False
    return kind != CONF_FIELDS or str(item.get("value") or "0") in ("0", "0.0")


def assign(
    old: Mapping[str, Mapping[str, str]], picked: Mapping[str, list[str]], dashboard: Mapping[str, Any]
) -> tuple[dict[str, dict[str, str]], str | None]:
    """Give each picked entity a number on the dashboard.

    An entity keeps the number it has. A new one gets the first number that nothing else uses.
    Returns the numbers, and the part of the dashboard that is full, if any.
    """
    result: dict[str, dict[str, str]] = {}
    for kind, count in SLOTS.items():
        wanted = list(dict.fromkeys(picked.get(kind, [])))
        before = old.get(kind, {})
        slots = {n: entity for n, entity in before.items() if entity in wanted}
        in_use = {
            str(item["n"])
            for item in dashboard.get(kind, [])
            if str(item["n"]) not in before and not is_unused(kind, item)
        }
        free = [str(n) for n in range(1, count + 1) if str(n) not in slots and str(n) not in in_use]
        for entity in wanted:
            if entity in slots.values():
                continue
            if not free:
                return {}, kind
            slots[free.pop(0)] = entity
        result[kind] = dict(sorted(slots.items(), key=lambda x: int(x[0])))
    return result, None


async def name_on_dashboard(
    hass: HomeAssistant,
    client: IoTAlwaysClient,
    old: Mapping[str, Mapping[str, str]],
    new: Mapping[str, Mapping[str, str]],
    empty_fields: list[int] | None = None,
) -> None:
    """Give new items their name, unit and limits on the dashboard, and hide the ones that left."""
    items: dict[str, Any] = {}
    off: dict[str, list[int]] = {CONF_FIELDS: list(empty_fields)} if empty_fields else {}
    for kind in SLOTS:
        before, after = old.get(kind, {}), new.get(kind, {})
        if fresh := {n: describe(hass, kind, e) for n, e in after.items() if before.get(n) != e}:
            items[kind] = fresh
        if gone := [int(n) for n in before if n not in after]:
            off[kind] = off.get(kind, []) + gone
    if off:
        items["off"] = off
    if items:
        await client.set_up(items)


class IoTAlwaysConfigFlow(ConfigFlow, domain=DOMAIN):
    """First the API key, then what to show."""

    VERSION = 1

    def __init__(self) -> None:
        """Start empty."""
        self._key = ""
        self._dashboard: dict[str, Any] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: Any) -> IoTAlwaysOptionsFlow:
        """The Configure button."""
        return IoTAlwaysOptionsFlow()

    async def _check(self, key: str) -> str | None:
        """Try the key. Returns an error name or None."""
        if not re.fullmatch(r"[A-Za-z0-9]{6,40}", key):
            return "invalid_auth"
        try:
            self._dashboard = await IoTAlwaysClient(async_get_clientsession(self.hass), key).dashboard()
        except IoTAlwaysAuthError:
            return "invalid_auth"
        except IoTAlwaysError as err:
            _LOGGER.warning("Cannot reach IoTAlways: %s", err)
            return "cannot_connect"
        self._key = key
        return None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the API key."""
        errors: dict[str, str] = {}
        if user_input is not None:
            key = user_input[CONF_API_KEY].strip()
            if (error := await self._check(key)) is None:
                await self.async_set_unique_id(hashlib.sha256(key.encode()).hexdigest()[:32], raise_on_progress=False)
                self._abort_if_unique_id_configured()
                return await self.async_step_pick()
            errors["base"] = error
        return self.async_show_form(step_id="user", data_schema=KEY_SCHEMA, errors=errors)

    async def async_step_pick(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask what to show on the dashboard."""
        errors: dict[str, str] = {}
        if user_input is not None:
            slots, full = assign({}, user_input, self._dashboard)
            if full:
                errors[full] = "full"
            else:
                error = None
                if user_input[CONF_NAME_ITEMS]:
                    # a new project starts with four empty fields: hide the ones that stay empty
                    empty = [
                        item["n"]
                        for item in self._dashboard.get(CONF_FIELDS, [])
                        if self._dashboard.get("ago") is None
                        and slots[CONF_FIELDS]
                        and str(item["n"]) not in slots[CONF_FIELDS]
                        and is_unused(CONF_FIELDS, item)
                    ]
                    error = await _name(self.hass, self._key, {}, slots, empty)
                if error:
                    errors["base"] = error
                else:
                    return self.async_create_entry(
                        title=self._dashboard.get("title") or "IoTAlways",
                        data={CONF_API_KEY: self._key},
                        options={**slots, CONF_NAME_ITEMS: user_input[CONF_NAME_ITEMS]},
                    )
        schema = pick_schema(self.hass, {}, True)
        return self.async_show_form(
            step_id="pick",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
            description_placeholders={"project": self._dashboard.get("title") or "IoTAlways"},
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """The key is not accepted any more."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the new key."""
        errors: dict[str, str] = {}
        if user_input is not None:
            key = user_input[CONF_API_KEY].strip()
            if (error := await self._check(key)) is None:
                return self.async_update_reload_and_abort(
                    self._get_reauth_entry(),
                    unique_id=hashlib.sha256(key.encode()).hexdigest()[:32],
                    data={CONF_API_KEY: key},
                )
            errors["base"] = error
        return self.async_show_form(step_id="reauth_confirm", data_schema=KEY_SCHEMA, errors=errors)


async def _name(
    hass: HomeAssistant,
    key: str,
    old: Mapping[str, Mapping[str, str]],
    new: Mapping[str, Mapping[str, str]],
    empty_fields: list[int] | None = None,
) -> str | None:
    """Name the items. Returns an error name or None."""
    try:
        await name_on_dashboard(hass, IoTAlwaysClient(async_get_clientsession(hass), key), old, new, empty_fields)
    except IoTAlwaysError as err:
        _LOGGER.warning("The dashboard items were not named: %s", err)
        return "cannot_name"
    return None


class IoTAlwaysOptionsFlow(OptionsFlowWithReload):
    """Change what is shown, the numbers and the timing."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the menu."""
        return self.async_show_menu(step_id="init", menu_options=["pick", *SLOTS, "timing"])

    def _slots(self) -> dict[str, dict[str, str]]:
        return {kind: dict(self.config_entry.options.get(kind, {})) for kind in SLOTS}

    async def async_step_pick(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The same four lists as in the first setup."""
        errors: dict[str, str] = {}
        old = self._slots()
        key = self.config_entry.data[CONF_API_KEY]
        if user_input is not None:
            try:
                dashboard = await IoTAlwaysClient(async_get_clientsession(self.hass), key).dashboard()
            except IoTAlwaysError:
                errors["base"] = "cannot_connect"
            else:
                slots, full = assign(old, user_input, dashboard)
                if full:
                    errors[full] = "full"
                elif user_input[CONF_NAME_ITEMS] and (error := await _name(self.hass, key, old, slots)):
                    errors["base"] = error
                else:
                    return self._save({**slots, CONF_NAME_ITEMS: user_input[CONF_NAME_ITEMS]})
        schema = pick_schema(self.hass, old, self.config_entry.options.get(CONF_NAME_ITEMS, True))
        return self.async_show_form(
            step_id="pick",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
            description_placeholders={"project": self.config_entry.title},
        )

    async def _numbers(self, kind: str, user_input: dict[str, Any] | None) -> ConfigFlowResult:
        """One box for each number, for people who want to choose field 7 themselves."""
        old = self._slots()
        errors: dict[str, str] = {}
        if user_input is not None:
            chosen = {str(n): user_input[f"n{n}"] for n in range(1, SLOTS[kind] + 1) if user_input.get(f"n{n}")}
            new = {**old, kind: chosen}
            if len(set(chosen.values())) < len(chosen) and kind in (CONF_BUTTONS, CONF_SETTINGS):
                errors["base"] = "twice"
            elif self.config_entry.options.get(CONF_NAME_ITEMS, True) and (
                error := await _name(self.hass, self.config_entry.data[CONF_API_KEY], old, new)
            ):
                errors["base"] = error
            else:
                return self._save({kind: chosen})
        skip = own_entities(self.hass)
        schema = vol.Schema(
            {
                vol.Optional(f"n{n}"): EntitySelector(EntitySelectorConfig(domain=DOMAINS[kind], exclude_entities=skip))
                for n in range(1, SLOTS[kind] + 1)
            }
        )
        now = user_input or {f"n{n}": entity for n, entity in old[kind].items()}
        return self.async_show_form(
            step_id=kind,
            data_schema=self.add_suggested_values_to_schema(schema, now),
            errors=errors,
            description_placeholders={"names": self._names(kind)},
        )

    def _names(self, kind: str) -> str:
        """List what the dashboard calls each number now."""
        coordinator = getattr(self.config_entry, "runtime_data", None)
        items = coordinator.data.get(kind, []) if coordinator and coordinator.data else []
        return ", ".join(f"{item['n']} = {item['label']}" for item in items) or "-"

    async def async_step_fields(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Field numbers."""
        return await self._numbers(CONF_FIELDS, user_input)

    async def async_step_lights(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Light numbers."""
        return await self._numbers(CONF_LIGHTS, user_input)

    async def async_step_buttons(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Button numbers."""
        return await self._numbers(CONF_BUTTONS, user_input)

    async def async_step_settings(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Setting numbers."""
        return await self._numbers(CONF_SETTINGS, user_input)

    async def async_step_timing(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """How often."""
        if user_input is not None:
            return self._save({key: int(value) for key, value in user_input.items()})
        options = self.config_entry.options

        def seconds(low: int, high: int) -> NumberSelector:
            return NumberSelector(
                NumberSelectorConfig(min=low, max=high, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="s")
            )

        return self.async_show_form(
            step_id="timing",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SEND_EVERY, default=options.get(CONF_SEND_EVERY, DEFAULT_SEND_EVERY)): seconds(
                        15, 3600
                    ),
                    vol.Required(CONF_CHECK_EVERY, default=options.get(CONF_CHECK_EVERY, DEFAULT_CHECK_EVERY)): seconds(
                        5, 600
                    ),
                }
            ),
        )

    def _save(self, changes: dict[str, Any]) -> ConfigFlowResult:
        return self.async_create_entry(data={**self.config_entry.options, **changes})
