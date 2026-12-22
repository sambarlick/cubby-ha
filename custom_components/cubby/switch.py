"""Pause Cubby for a child, all of it or one category."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import PAUSABLE, has_category
from .coordinator import CubbyConfigEntry, CubbyCoordinator
from .entity import CubbyEntity, add_for_each_kid

PARALLEL_UPDATES = 1
# "pause" stops everything. The others stop one category; learning stays open.
PAUSE = SwitchEntityDescription(key="pause", translation_key="pause")
CATEGORY_PAUSES = {c: SwitchEntityDescription(key=f"pause_{c}", translation_key=f"pause_{c}") for c in PAUSABLE}


async def async_setup_entry(
    hass: HomeAssistant, entry: CubbyConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the pause switches for each child."""

    def build(coordinator: CubbyCoordinator, kid_id: int) -> list[CubbyPause]:
        switches = [CubbyPause(coordinator, kid_id, PAUSE)]
        for category, description in CATEGORY_PAUSES.items():
            # Older Cubby servers can only pause everything.
            if description.key in coordinator.data[kid_id] and has_category(coordinator.features, category):
                switches.append(CubbyPause(coordinator, kid_id, description))
        return switches

    add_for_each_kid(entry, async_add_entities, build)


class CubbyPause(CubbyEntity, SwitchEntity):
    """On means paused."""

    @property
    def _what(self) -> str:
        return self.entity_description.key.removeprefix("pause_") if self.entity_description.key != "pause" else "all"

    @property
    def is_on(self) -> bool:
        return self.kid["paused" if self._what == "all" else self.entity_description.key]

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.run(self.kid_id, "pause", what=self._what)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.run(self.kid_id, "resume", what=self._what)
