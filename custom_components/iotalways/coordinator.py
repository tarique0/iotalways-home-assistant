"""Keeps Home Assistant and the IoTAlways dashboard in step."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from time import monotonic
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import IoTAlwaysAuthError, IoTAlwaysClient, IoTAlwaysError, IoTAlwaysRefused
from .const import (
    CONF_BUTTONS,
    CONF_CHECK_EVERY,
    CONF_FIELDS,
    CONF_LIGHTS,
    CONF_SEND_EVERY,
    CONF_SETTINGS,
    DEFAULT_CHECK_EVERY,
    DEFAULT_SEND_EVERY,
    DOMAIN,
    PUSH_DOMAINS,
    SLOTS,
)
from .convert import field_value, is_on, setting_value, usable

_LOGGER = logging.getLogger(__name__)

# After a press on the dashboard the device gets this long before its real state is sent back.
SETTLE_SECONDS = 20

type IoTAlwaysConfigEntry = ConfigEntry[IoTAlwaysCoordinator]


class IoTAlwaysCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Reads the dashboard, sends the chosen entities and carries out presses and settings."""

    config_entry: IoTAlwaysConfigEntry

    def __init__(self, hass: HomeAssistant, entry: IoTAlwaysConfigEntry, client: IoTAlwaysClient) -> None:
        """Prepare; nothing is sent yet."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=entry.options.get(CONF_CHECK_EVERY, DEFAULT_CHECK_EVERY)),
            always_update=False,
        )
        self.client = client
        self.map: dict[str, dict[int, str]] = {
            kind: {int(n): entity for n, entity in entry.options.get(kind, {}).items()} for kind in SLOTS
        }
        self._send_every = entry.options.get(CONF_SEND_EVERY, DEFAULT_SEND_EVERY)
        self._next_send = 0.0
        # One request after the other: an answer that is older than a press must never undo it.
        self._lock = asyncio.Lock()
        # What the dashboard has, as far as we know: {1: True} and {1: 21.5}
        self._buttons: dict[int, bool] = {}
        self._settings: dict[int, float | None] = {}
        self._changed: dict[tuple[str, int], float] = {}
        self._confirm: dict[int, float | None] = {}
        self._first = True
        self._warned: set[str] = set()
        self._push_soon = Debouncer(
            hass, _LOGGER, cooldown=1.0, immediate=False, function=self._send_changes, background=True
        )

    @callback
    def async_start(self) -> None:
        """Follow the chosen entities."""
        watched = {entity for kind in (CONF_LIGHTS, CONF_BUTTONS, CONF_SETTINGS) for entity in self.map[kind].values()}
        if watched:
            self.config_entry.async_on_unload(
                async_track_state_change_event(self.hass, list(watched), self._state_changed)
            )
        self.config_entry.async_on_unload(self._push_soon.async_shutdown)

    async def _state_changed(self, event: Event[EventStateChangedData]) -> None:
        if usable(event.data["new_state"]):
            # it did what the dashboard asked, or somebody switched it by hand: this is the real state now
            for kind, number in list(self._changed):
                if self.map[kind][number] == event.data["entity_id"]:
                    del self._changed[kind, number]
                    if kind == CONF_SETTINGS and setting_value(event.data["new_state"]) == self._settings.get(number):
                        self._confirm[number] = self._settings[number]
            await self._push_soon.async_call()

    # ---- the regular round -------------------------------------------------

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            async with self._lock:
                await self._send_fields()
                data = await self.client.dashboard()
                actions = await self._read_dashboard(data)
                await self._correct_dashboard()
        except IoTAlwaysAuthError as err:
            raise ConfigEntryAuthFailed("The API key is not accepted any more") from err
        except IoTAlwaysError as err:
            raise UpdateFailed(f"IoTAlways: {err}") from err
        for kind, number, value in actions:
            self.config_entry.async_create_background_task(
                self.hass, self._act(kind, number, value), f"{DOMAIN} {kind} {number}"
            )
        # "ago" and "entry" change on every read. Without them nothing is written when nothing happened.
        return {k: v for k, v in data.items() if k not in ("ago", "entry", "time")}

    async def _send_fields(self) -> None:
        """Send all fields and lights when it is time."""
        if monotonic() < self._next_send:
            return
        values: dict[str, Any] = {}
        for number, entity in self.map[CONF_FIELDS].items():
            if (value := field_value(self.hass.states.get(entity))) is not None:
                values[f"field{number}"] = value
        values |= self._light_values()
        if values:
            await self.client.send(values)
        # while Home Assistant starts, many entities have no state yet: send again at the next check
        self._next_send = monotonic() + self._send_every if self.hass.is_running else 0.0

    def _light_values(self) -> dict[str, int]:
        return {
            f"led{number}": int(is_on(state))
            for number, entity in self.map[CONF_LIGHTS].items()
            if usable(state := self.hass.states.get(entity))
        }

    async def _read_dashboard(self, data: dict[str, Any]) -> list[tuple[str, int, Any]]:
        """Find what somebody pressed or changed since the last read."""
        actions: list[tuple[str, int, Any]] = []
        for kind, known in ((CONF_BUTTONS, self._buttons), (CONF_SETTINGS, self._settings)):
            shown = {item["n"] for item in data.get(kind, [])}
            for number in [n for n in known if n not in shown]:
                del known[number]
            for number, entity in self.map[kind].items():
                if number not in shown:
                    self._warn(f"{kind[:-1]} {number} ({entity}) is switched off in Configure on iotalways.com")
        for button in data.get("buttons", []):
            number, on = button["n"], bool(button["state"])
            if (entity := self.map[CONF_BUTTONS].get(number)) is None:
                continue
            if entity.split(".")[0] in PUSH_DOMAINS:
                if on:
                    await self._try(self.client.press(number, False))  # a push happens once
                    button["state"] = 0
                    if not self._first:  # a press from before the start is too old to carry out
                        actions.append((CONF_BUTTONS, number, True))
                continue
            if number in self._buttons and self._buttons[number] != on:
                actions.append((CONF_BUTTONS, number, on))
                self._changed[CONF_BUTTONS, number] = monotonic()
            self._buttons[number] = on
        for setting in data.get("settings", []):
            number, value = setting["n"], setting["value"]
            if number not in self.map[CONF_SETTINGS]:
                continue
            if value is None:
                self._settings[number] = None
                continue
            known_value = self._settings.get(number)
            if known_value is not None and abs(known_value - value) > 1e-6:
                actions.append((CONF_SETTINGS, number, float(value)))
                self._changed[CONF_SETTINGS, number] = monotonic()
            self._settings[number] = float(value)
            applied = setting_value(self.hass.states.get(self.map[CONF_SETTINGS][number]))
            if not setting.get("applied") and applied is not None and abs(applied - value) < 1e-6:
                self._confirm[number] = value
        self._first = False
        return actions

    async def _correct_dashboard(self) -> None:
        """Home Assistant knows the real state, so the dashboard follows it."""
        now = monotonic()

        def settled(kind: str, number: int) -> bool:
            return now - self._changed.get((kind, number), -SETTLE_SECONDS) >= SETTLE_SECONDS

        for number, entity in self.map[CONF_BUTTONS].items():
            state = self.hass.states.get(entity)
            if number not in self._buttons or not usable(state) or not settled(CONF_BUTTONS, number):
                continue
            if self._buttons[number] != is_on(state) and await self._try(self.client.press(number, is_on(state))):
                self._buttons[number] = is_on(state)
        for number, entity in self.map[CONF_SETTINGS].items():
            value = setting_value(self.hass.states.get(entity))
            if value is None or number not in self._settings or not settled(CONF_SETTINGS, number):
                continue
            known = self._settings[number]
            if (known is None or abs(known - value) > 1e-6) and await self._try(
                self.client.change_setting(number, value)
            ):
                self._settings[number] = value
                self._confirm[number] = value
        if self._confirm:
            values = {f"set{number}": value for number, value in self._confirm.items()}
            if await self._try(self.client.send(values)):
                self._confirm.clear()

    async def _try(self, request: Any) -> bool:
        """Run one request. A refusal, such as a button that is off in Configure, must not stop the rest."""
        try:
            await request
        except IoTAlwaysRefused as err:
            self._warn(f"the website refused a change: {err}")
            return False
        return True

    def _warn(self, text: str) -> None:
        if text not in self._warned:
            self._warned.add(text)
            _LOGGER.warning("IoTAlways: %s", text)

    # ---- changes in Home Assistant -------------------------------------------

    async def _send_changes(self) -> None:
        """Something changed here: show it on the dashboard at once."""
        try:
            async with self._lock:
                if self._first:
                    return
                await self._correct_dashboard()
                if lights := self._light_values():
                    await self.client.send(lights)
        except IoTAlwaysError as err:
            _LOGGER.debug("Not sent, the next round tries again: %s", err)

    # ---- presses and settings from the dashboard -------------------------------

    async def _act(self, kind: str, number: int, value: Any) -> None:
        entity = self.map[kind][number]
        domain = entity.split(".")[0]
        data: dict[str, Any] = {ATTR_ENTITY_ID: entity}
        if kind == CONF_SETTINGS:
            if domain == "climate":
                service, data["temperature"] = "set_temperature", value
            elif domain in ("select", "input_select"):
                state = self.hass.states.get(entity)
                options = state.attributes.get("options", []) if state else []
                if not 0 <= int(value) < len(options):
                    return
                service, data["option"] = "select_option", options[int(value)]
            else:
                service, data["value"] = "set_value", value
        elif domain in ("button", "input_button"):
            service = "press"
        elif domain in PUSH_DOMAINS:
            service = "turn_on"
        elif domain in ("cover", "valve"):
            service = f"{'open' if value else 'close'}_{domain}"
        else:
            service = "turn_on" if value else "turn_off"
        try:
            await self.hass.services.async_call(domain, service, data, blocking=True)
        except (HomeAssistantError, ValueError) as err:
            _LOGGER.warning("The dashboard asked for %s.%s on %s, but it failed: %s", domain, service, entity, err)

    # ---- for the entities of this integration ------------------------------------

    async def async_press(self, number: int, on: bool) -> None:
        """Press a dashboard button from Home Assistant."""
        await self._from_entity(self.client.press(number, on))

    async def async_change_setting(self, number: int, value: float) -> None:
        """Change a dashboard setting from Home Assistant."""
        await self._from_entity(self.client.change_setting(number, value))

    async def _from_entity(self, request: Any) -> None:
        try:
            async with self._lock:
                await request
        except IoTAlwaysError as err:
            raise HomeAssistantError(f"IoTAlways: {err}") from err
        await self.async_refresh()
