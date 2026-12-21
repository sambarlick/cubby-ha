"""Opening and closing times."""

from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity, TimeEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import CubbyConfigEntry, CubbyCoordinator
from .entity import CubbyEntity, add_for_each_kid

PARALLEL_UPDATES = 1
# The keys match Cubby's own setting names.
TIMES = tuple(
    TimeEntityDescription(key=key, translation_key=key, entity_category=EntityCategory.CONFIG)
    for key in ("start", "end")
)


async def async_setup_entry(
    hass: HomeAssistant, entry: CubbyConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the opening hours for each child."""

    def build(coordinator: CubbyCoordinator, kid_id: int) -> list[CubbyTime]:
        # Older Cubby servers don't send the closing time.
        if "end" not in coordinator.data[kid_id]:
            return []
        return [CubbyTime(coordinator, kid_id, description) for description in TIMES]

    add_for_each_kid(entry, async_add_entities, build)


class CubbyTime(CubbyEntity, TimeEntity):
    """When Cubby opens or closes for one child."""

    @property
    def native_value(self) -> time:
        return time.fromisoformat(self.kid[self.entity_description.key])

    async def async_set_value(self, value: time) -> None:
        await self.coordinator.run(self.kid_id, "set", **{self.entity_description.key: value.strftime("%H:%M")})
