"""Fetches every child from Cubby in one request."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import CubbyAuthError, CubbyClient, CubbyError
from .const import DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)

type CubbyConfigEntry = ConfigEntry[CubbyCoordinator]


class CubbyCoordinator(DataUpdateCoordinator[dict[int, dict[str, Any]]]):
    """Holds the latest state, keyed by Cubby's own id for each child."""

    config_entry: CubbyConfigEntry

    def __init__(self, hass: HomeAssistant, entry: CubbyConfigEntry, client: CubbyClient) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=SCAN_INTERVAL)
        self.client = client
        # Optional parts this Cubby server has set up, such as Emby and YouTube.
        self.features: dict[str, bool] = {}
        # The server's own version and whether new images are waiting, or None on older servers.
        self.server: dict[str, Any] | None = None
        self.site = "Cubby"
        # Things waiting for a grown-up: requests from the children, and new devices.
        self.requests: list[dict[str, Any]] = []
        self.waiting_devices: list[dict[str, Any]] | None = None
        self.wrong_pins = 0
        self.alerts: Any = None         # CubbyAlerts, set once the entry is set up

    async def _async_update_data(self) -> dict[int, dict[str, Any]]:
        try:
            data = await self.client.get()
        except CubbyAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except CubbyError as err:
            raise UpdateFailed(str(err)) from err
        kids = {kid["id"]: kid for kid in data["children"]}
        self.features = data.get("features") or {}
        self.server = data.get("server")
        self.site = data.get("site") or "Cubby"
        self.requests = data.get("requests") or []
        self.waiting_devices = data.get("waiting_devices")     # None on servers too old to list them
        self.wrong_pins = int(data.get("wrong_pins") or 0)
        self._remove_old_devices(kids)
        return kids

    def _remove_old_devices(self, kids: dict[int, dict[str, Any]]) -> None:
        """Drop devices for children who were removed in Cubby."""
        registry = dr.async_get(self.hass)
        current = {(DOMAIN, f"{self.config_entry.entry_id}_{kid_id}") for kid_id in kids}
        current.add((DOMAIN, self.config_entry.entry_id))      # the server itself
        for device in dr.async_entries_for_config_entry(registry, self.config_entry.entry_id):
            if not device.identifiers & current:
                registry.async_remove_device(device.id)

    async def run_server(self, action: str) -> None:
        """Send a server action, such as installing an update."""
        try:
            await self.client.server_action(action)
        except CubbyAuthError as err:
            self.config_entry.async_start_reauth(self.hass)
            raise HomeAssistantError(str(err)) from err
        except CubbyError as err:
            raise HomeAssistantError(str(err)) from err
        await self.async_refresh()

    async def answer(self, body: dict[str, Any]) -> None:
        """Answer a child's request or a waiting device, then refresh. Errors come back as CubbyError."""
        try:
            await self.client.post(body)
        except CubbyAuthError:
            self.config_entry.async_start_reauth(self.hass)
            raise
        finally:
            await self.async_request_refresh()

    async def run(self, kid_id: int, action: str, **values: int | str) -> None:
        """Send an action, then refresh so the change shows straight away."""
        try:
            await self.client.action(kid_id, action, **values)
        except CubbyAuthError as err:
            self.config_entry.async_start_reauth(self.hass)
            raise HomeAssistantError(str(err)) from err
        except CubbyError as err:
            raise HomeAssistantError(str(err)) from err
        await self.async_refresh()
