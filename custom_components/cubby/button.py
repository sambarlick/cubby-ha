"""Give a child extra time."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import CubbyConfigEntry
from .entity import CubbyEntity, add_for_each_kid

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class CubbyButtonDescription(ButtonEntityDescription):
    """A fixed amount of extra time."""

    minutes: int


BUTTONS = tuple(
    CubbyButtonDescription(key=f"add_{n}", translation_key=f"add_{n}", minutes=n) for n in (15, 30)
)


async def async_setup_entry(
    hass: HomeAssistant, entry: CubbyConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the extra time buttons for each child."""
    add_for_each_kid(entry, async_add_entities, lambda c, kid: [CubbyAddTime(c, kid, d) for d in BUTTONS])


class CubbyAddTime(CubbyEntity, ButtonEntity):
    """Adds time for today only."""

    entity_description: CubbyButtonDescription

    async def async_press(self) -> None:
        await self.coordinator.run(self.kid_id, "bonus", minutes=self.entity_description.minutes)
