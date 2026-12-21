"""Whether a child is using Cubby right now."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import CubbyConfigEntry
from .entity import CubbyEntity, add_for_each_kid

PARALLEL_UPDATES = 0
PLAYING = BinarySensorEntityDescription(
    key="playing", translation_key="playing", device_class=BinarySensorDeviceClass.RUNNING
)


async def async_setup_entry(
    hass: HomeAssistant, entry: CubbyConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the playing sensor for each child."""
    add_for_each_kid(entry, async_add_entities, lambda c, kid: [CubbyPlaying(c, kid, PLAYING)])


class CubbyPlaying(CubbyEntity, BinarySensorEntity):
    """On while a game or site is open on screen."""

    @property
    def is_on(self) -> bool:
        return self.kid["playing"]
