"""Small client for the Cubby API."""

from __future__ import annotations

import asyncio
from typing import Any

from aiohttp import ClientError, ClientSession


class CubbyError(Exception):
    """Cubby could not be reached, or gave an unexpected answer."""


class CubbyAuthError(CubbyError):
    """The token was refused."""


class CubbyOutdatedError(CubbyError):
    """The server is too old for this integration."""


class CubbyClient:
    """Talks to one Cubby server."""

    def __init__(self, session: ClientSession, url: str, token: str) -> None:
        self._session = session
        self._endpoint = f"{url.rstrip('/')}/api/ha"
        self._headers = {"Authorization": f"Bearer {token}"}

    async def _request(self, method: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            async with asyncio.timeout(10):
                # Never follow a redirect: it could carry the token somewhere else.
                async with self._session.request(
                    method, self._endpoint, json=body, headers=self._headers, allow_redirects=False
                ) as resp:
                    if resp.status in (401, 403):
                        raise CubbyAuthError("Cubby refused the token")
                    if 300 <= resp.status < 400:
                        raise CubbyError("Cubby redirected the request. Check the address, including https")
                    data = await resp.json()
                    if resp.status >= 400:
                        raise CubbyError(data.get("error") or f"Cubby answered {resp.status}")
        except (ClientError, TimeoutError, ValueError) as err:
            raise CubbyError(f"Cannot reach Cubby: {err or type(err).__name__}") from err
        if not isinstance(data, dict):
            raise CubbyError("Unexpected answer from Cubby")
        return data

    async def get(self) -> dict[str, Any]:
        """Return the server name and every child."""
        data = await self._request("GET")
        if "children" not in data:
            raise CubbyOutdatedError("Cubby needs updating")
        return data

    async def server_action(self, action: str) -> None:
        """Ask the server to check for, or install, a new version of itself."""
        await self._request("POST", {"action": action})

    async def post(self, body: dict[str, Any]) -> None:
        """Send any action, such as an answer to a child's request."""
        await self._request("POST", body)

    async def action(self, kid_id: int, action: str, **values: int | str) -> None:
        """Run one action for one child."""
        await self._request("POST", {"id": kid_id, "action": action, **values})
