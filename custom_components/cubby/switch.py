"""Pause Cubby for a child."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import CubbyConfigEntry
from .entity import CubbyEntity, add_for_each_kid

PARALLEL_UPDATES = 1
PAUSE = SwitchEntityDescription(key="pause", translation_key="pause")


async def async_setup_entry(
    hass: HomeAssistant, entry: CubbyConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the pause switch for each child."""
    add_for_each_kid(entry, async_add_entities, lambda c, kid: [CubbyPause(c, kid, PAUSE)])


class CubbyPause(CubbyEntity, SwitchEntity):
    """On means paused."""

    @property
    def is_on(self) -> bool:
        return self.kid["paused"]

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.run(self.kid_id, "pause")

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.run(self.kid_id, "resume")
