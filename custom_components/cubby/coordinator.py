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

    async def _async_update_data(self) -> dict[int, dict[str, Any]]:
        try:
            data = await self.client.get()
        except CubbyAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except CubbyError as err:
            raise UpdateFailed(str(err)) from err
        kids = {kid["id"]: kid for kid in data["children"]}
        self.features = data.get("features") or {}
        self._remove_old_devices(kids)
        return kids

    def _remove_old_devices(self, kids: dict[int, dict[str, Any]]) -> None:
        """Drop devices for children who were removed in Cubby."""
        registry = dr.async_get(self.hass)
        current = {(DOMAIN, f"{self.config_entry.entry_id}_{kid_id}") for kid_id in kids}
        for device in dr.async_entries_for_config_entry(registry, self.config_entry.entry_id):
            if not device.identifiers & current:
                registry.async_remove_device(device.id)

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
