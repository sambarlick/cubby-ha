"""Shows when the Cubby server has new images, and installs them."""

from __future__ import annotations

import time
from typing import Any

from homeassistant.components.update import UpdateDeviceClass, UpdateEntity, UpdateEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import CubbyConfigEntry, CubbyCoordinator

PARALLEL_UPDATES = 1
# How long to show "installing" while Cubby restarts on its new images.
INSTALL_WAIT = 15 * 60


async def async_setup_entry(
    hass: HomeAssistant, entry: CubbyConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the update entity, if this Cubby server reports its version."""
    if entry.runtime_data.server is not None:
        async_add_entities([CubbyServerUpdate(entry.runtime_data)])


class CubbyServerUpdate(CoordinatorEntity[CubbyCoordinator], UpdateEntity):
    """One entity for the whole server: its version, and Install when new images are waiting."""

    _attr_has_entity_name = True
    _attr_translation_key = "server"
    _attr_device_class = UpdateDeviceClass.FIRMWARE
    _attr_release_url = "https://github.com/sambarlick/cubby-server/commits/main"

    def __init__(self, coordinator: CubbyCoordinator) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_server_update"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=coordinator.site,
            manufacturer="Cubby",
            model="Server",
            configuration_url=f"{entry.data['url']}/parent",
        )
        self._installing_since: float | None = None
        self._installing_from: str | None = None

    @property
    def _server(self) -> dict[str, Any]:
        return self.coordinator.server or {}

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.server is not None

    @property
    def supported_features(self) -> UpdateEntityFeature:
        if not self._server.get("can_update"):
            return UpdateEntityFeature(0)
        # PROGRESS lets the card show "installing" while Cubby restarts on its new images.
        return UpdateEntityFeature.INSTALL | UpdateEntityFeature.PROGRESS

    @property
    def installed_version(self) -> str | None:
        return self._server.get("version")

    @property
    def latest_version(self) -> str | None:
        # Cubby knows a newer image is waiting, not its version, so it's named plainly.
        return "New version" if self._server.get("updates") else self.installed_version

    def version_is_newer(self, latest_version: str, installed_version: str) -> bool:
        return bool(self._server.get("updates"))

    @property
    def release_summary(self) -> str | None:
        parts = self._server.get("updates") or []
        if self._server.get("error"):
            return str(self._server["error"])
        return f"New images for: {', '.join(parts)}." if parts else None

    @property
    def in_progress(self) -> bool:
        if self._installing_since is not None:
            done = self.installed_version != self._installing_from or not self._server.get("updates")
            if done or time.monotonic() - self._installing_since > INSTALL_WAIT:
                self._installing_since = None
        return self._installing_since is not None or bool(self._server.get("updating"))

    async def async_update(self) -> None:
        """Check for updates (Settings > Updates, or the update_entity action) asks Cubby to look now."""
        if self._server.get("can_update"):
            await self.coordinator.run_server("check_updates")
        else:
            await super().async_update()

    async def async_install(self, version: str | None, backup: bool, **kwargs: Any) -> None:
        """Ask Cubby's updater to pull the new images. Cubby may restart while it does."""
        self._installing_since, self._installing_from = time.monotonic(), self.installed_version
        await self.coordinator.run_server("update")
