"""Constants of the IoTAlways integration."""

from homeassistant.const import Platform

DOMAIN = "iotalways"
BASE_URL = "https://iotalways.com"

CONF_FIELDS = "fields"
CONF_LIGHTS = "lights"
CONF_BUTTONS = "buttons"
CONF_SETTINGS = "settings"
CONF_SEND_EVERY = "send_every"
CONF_CHECK_EVERY = "check_every"
CONF_NAME_ITEMS = "name_items"

DEFAULT_SEND_EVERY = 60
DEFAULT_CHECK_EVERY = 10

# How many of each the dashboard has.
SLOTS = {CONF_FIELDS: 24, CONF_LIGHTS: 8, CONF_BUTTONS: 8, CONF_SETTINGS: 8}

# Domains that only start something: a push button on the dashboard.
PUSH_DOMAINS = ("script", "scene", "button", "input_button")
# Domains that are on or off: an on/off button on the dashboard.
TOGGLE_DOMAINS = (
    "switch",
    "light",
    "fan",
    "input_boolean",
    "automation",
    "climate",
    "humidifier",
    "siren",
    "cover",
    "valve",
)

# Which Home Assistant entities fit which part of the dashboard.
DOMAINS = {
    CONF_FIELDS: [
        "sensor",
        "number",
        "input_number",
        "counter",
        "climate",
        "weather",
        "binary_sensor",
        "select",
        "input_select",
        "input_text",
        "person",
        "device_tracker",
    ],
    CONF_LIGHTS: [
        "binary_sensor",
        "switch",
        "light",
        "fan",
        "input_boolean",
        "climate",
        "humidifier",
        "cover",
        "valve",
        "lock",
        "person",
        "device_tracker",
        "media_player",
        "automation",
    ],
    CONF_BUTTONS: [*TOGGLE_DOMAINS, *PUSH_DOMAINS],
    CONF_SETTINGS: ["number", "input_number", "select", "input_select", "climate"],
}

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.TIME,
]
