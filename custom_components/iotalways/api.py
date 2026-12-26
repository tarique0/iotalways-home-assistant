"""Talks to the IoTAlways website."""

from __future__ import annotations

from typing import Any

import aiohttp

from .const import BASE_URL

TIMEOUT = aiohttp.ClientTimeout(total=20)


class IoTAlwaysError(Exception):
    """The website cannot be reached or gave an unexpected answer."""


class IoTAlwaysAuthError(IoTAlwaysError):
    """The API key is wrong."""


class IoTAlwaysRefused(IoTAlwaysError):
    """The website understood the request and said no."""


class IoTAlwaysClient:
    """One IoTAlways project."""

    def __init__(self, session: aiohttp.ClientSession, api_key: str) -> None:
        """Remember the session and the key."""
        self._session = session
        self._key = api_key

    async def _request(self, path: str, **kwargs: Any) -> dict[str, Any]:
        """Send a POST request, so that the key is never part of a web address."""
        try:
            async with self._session.post(
                f"{BASE_URL}/{path}", timeout=TIMEOUT, allow_redirects=False, **kwargs
            ) as reply:
                status = reply.status
                data = await reply.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise IoTAlwaysError(f"{path}: {type(err).__name__}") from err
        if not isinstance(data, dict):
            raise IoTAlwaysError(f"{path}: unexpected answer, HTTP {status}")
        if data.get("ok"):
            return data
        message = str(data.get("error") or data.get("message") or f"HTTP {status}")
        if status == 401 or "api_key" in message:
            raise IoTAlwaysAuthError(message)
        if status == 400:
            raise IoTAlwaysRefused(message)
        raise IoTAlwaysError(message)

    async def dashboard(self) -> dict[str, Any]:
        """Read everything the dashboard shows."""
        return await self._request("app_api.php", data={"action": "dash", "key": self._key})

    async def send(self, values: dict[str, Any]) -> None:
        """Send field1.., led1.. and set1.. values."""
        await self._request("post.php", json={"api_key": self._key, "format": "json", **values})

    async def press(self, number: int, on: bool) -> None:
        """Set a dashboard button."""
        await self._request(
            "app_api.php",
            data={"action": "press", "key": self._key, "n": number, "state": int(on)},
        )

    async def change_setting(self, number: int, value: float) -> None:
        """Change a dashboard setting."""
        await self._request(
            "app_api.php",
            data={"action": "setting", "key": self._key, "n": number, "value": value},
        )

    async def set_up(self, items: dict[str, Any]) -> None:
        """Name fields, lights, buttons and settings on the dashboard, and switch them on."""
        await self._request("ha_setup.php", json={"key": self._key, **items})
