"""Level and how time is limited, as drop-downs."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import CubbyConfigEntry, CubbyCoordinator
from .entity import CubbyEntity, add_for_each_kid

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class CubbySelectDescription(SelectEntityDescription):
    """One Cubby setting with a fixed set of choices. Options map to Cubby's own values."""

    setting: str
    values: dict[str, Any]
    read: Callable[[dict[str, Any]], Any]


SELECTS = (
    # Level sets how hard games are and which ones a child starts with.
    CubbySelectDescription(
        key="level",
        translation_key="level",
        entity_category=EntityCategory.CONFIG,
        setting="level",
        values={"little": 1, "middle": 2, "big": 3},
        options=["little", "middle", "big"],
        read=lambda kid: kid["level"],
    ),
    # A daily limit (weekday and weekend minutes), or play for a while then a break.
    CubbySelectDescription(
        key="limit_mode",
        translation_key="limit_mode",
        entity_category=EntityCategory.CONFIG,
        setting="mode",
        values={"daily": "daily", "play_then_break": "hourly"},
        options=["daily", "play_then_break"],
        read=lambda kid: kid["mode"],
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: CubbyConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the drop-downs for each child."""

    def build(coordinator: CubbyCoordinator, kid_id: int) -> list[CubbySelect]:
        # Older Cubby servers don't send these settings.
        if "level" not in coordinator.data[kid_id] or "mode" not in coordinator.data[kid_id]:
            return []
        return [CubbySelect(coordinator, kid_id, description) for description in SELECTS]

    add_for_each_kid(entry, async_add_entities, build)


class CubbySelect(CubbyEntity, SelectEntity):
    """One drop-down for one child."""

    entity_description: CubbySelectDescription

    @property
    def current_option(self) -> str | None:
        value = self.entity_description.read(self.kid)
        return next((o for o, v in self.entity_description.values.items() if v == value), None)

    async def async_select_option(self, option: str) -> None:
        d = self.entity_description
        await self.coordinator.run(self.kid_id, "set", **{d.setting: d.values[option]})
