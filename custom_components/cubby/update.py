"""Shows when the Cubby server has new images, and installs them."""

from __future__ import annotations

import time
from typing import Any

from homeassistant.components.update import UpdateDeviceClass, UpdateEntity, UpdateEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import CubbyConfigEntry, CubbyCoordinator
from .entity import server_device

PARALLEL_UPDATES = 1
RELEASES = "https://github.com/sambarlick/cubby-server/releases"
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

    def __init__(self, coordinator: CubbyCoordinator) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_server_update"
        self._attr_device_info = server_device(coordinator)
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
        # RELEASE_NOTES lists what's new, from the list the newest server image carries.
        return UpdateEntityFeature.INSTALL | UpdateEntityFeature.PROGRESS | UpdateEntityFeature.RELEASE_NOTES

    @property
    def installed_version(self) -> str | None:
        return self._server.get("version")

    @property
    def latest_version(self) -> str | None:
        # Cubby reads the version number of its newest images. Older servers (and a rebuild with the
        # same number) only know that newer images are waiting, so those are named plainly.
        if not self._server.get("updates"):
            return self.installed_version
        return self._server.get("latest") or "New version"

    @property
    def release_url(self) -> str | None:
        latest = self._server.get("latest")
        return f"{RELEASES}/tag/v{latest}" if latest else RELEASES

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        # Cubby's own games install by themselves, so they have a version but no Install.
        games = self._server.get("games")
        if not isinstance(games, dict):
            return None
        return {"games_version": games.get("version"), "games_error": games.get("error")}

    def version_is_newer(self, latest_version: str, installed_version: str) -> bool:
        return bool(self._server.get("updates"))

    @property
    def _notes(self) -> list[str]:
        return [str(n.get("text")) for n in self._server.get("notes") or [] if isinstance(n, dict) and n.get("text")]

    @property
    def release_summary(self) -> str | None:
        parts = self._server.get("updates") or []
        if self._server.get("error"):
            return str(self._server["error"])
        if not parts:
            return None
        notes = self._notes
        if not notes:
            return f"New images for: {', '.join(parts)}."
        # Home Assistant shows up to 255 characters here; the full list is in the release notes.
        summary = ""
        for note in notes:
            line = f"- {note}\n"
            if len(summary) + len(line) > 250:
                break
            summary += line
        return summary.rstrip() or notes[0][:250]

    async def async_release_notes(self) -> str | None:
        notes = self._notes
        if not notes:
            return self.release_summary
        return "\n".join(f"- {n}" for n in notes)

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
        try:
            await self.coordinator.run_server("update")
        except Exception:
            # It didn't start, so don't stay on "installing".
            self._installing_since = None
            self.async_write_ha_state()
            raise
