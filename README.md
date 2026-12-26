# IoTAlways for Home Assistant

Shows Home Assistant on your free [IoTAlways](https://iotalways.com) cloud dashboard and controls it from there. No YAML and no open ports.

![IoTAlways dashboard with values, buttons and settings from Home Assistant](https://raw.githubusercontent.com/tarique0/iotalways-home-assistant/main/images/dashboard.webp)

- Up to 24 values, 8 lights, 8 buttons and 8 settings, all picked from lists.
- Buttons and settings work both ways.
- Fields that an ESP8266 or another device sends to the same project appear in Home Assistant as entities.

Needs Home Assistant 2025.8 or newer and a free IoTAlways account.

## Install with HACS

[![Open this repository in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=tarique0&repository=iotalways-home-assistant&category=integration)

1. Press the button above. Or in HACS open the menu with three dots, choose Custom repositories, paste `https://github.com/tarique0/iotalways-home-assistant` and choose the type Integration.
2. Press Download and restart Home Assistant.

Without HACS: copy `custom_components/iotalways` to the `custom_components` folder of your Home Assistant configuration and restart.

## Set up

1. Log in at iotalways.com, open Configure and copy your API key.
2. In Home Assistant open Settings > Devices & services > Add integration, and search for IoTAlways.
3. Paste the API key, pick your entities and press Submit.

![Picking values, lights, switches and settings](https://raw.githubusercontent.com/tarique0/iotalways-home-assistant/main/images/pick.webp)

To change something later, press the gear next to IoTAlways in Devices & services.

Anyone who has your API key can press the buttons you add, so keep it private.

## Problems

Open an [issue](https://github.com/tarique0/iotalways-home-assistant/issues) and add the lines about `iotalways` from Settings > System > Logs. Never post your API key.
