"""Daily limits, as number boxes."""

from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberEntityDescription, NumberMode
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import CubbyConfigEntry
from .entity import CubbyEntity, add_for_each_kid

PARALLEL_UPDATES = 1
# The keys match Cubby's own setting names. 0 means no limit, or learning first turned off.
LIMITS = tuple(
    NumberEntityDescription(
        key=key,
        translation_key=key,
        device_class=NumberDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        native_min_value=0,
        native_max_value=top,
        native_step=1,
        mode=NumberMode.BOX,
        entity_category=EntityCategory.CONFIG,
    )
    for key, top in (("weekday", 1440), ("weekend", 1440), ("learn_first", 240))
)


async def async_setup_entry(
    hass: HomeAssistant, entry: CubbyConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the limits for each child."""
    add_for_each_kid(entry, async_add_entities, lambda c, kid: [CubbyLimit(c, kid, d) for d in LIMITS])


class CubbyLimit(CubbyEntity, NumberEntity):
    """One daily limit for one child."""

    @property
    def native_value(self) -> int:
        return self.kid[self.entity_description.key]

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.run(self.kid_id, "set", **{self.entity_description.key: int(value)})
