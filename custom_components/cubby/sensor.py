"""Time and status sensors."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import CubbyConfigEntry
from .entity import CubbyEntity, add_for_each_kid

PARALLEL_UPDATES = 0
STATUS = {"ok": "open", "paused": "paused", "done": "time_up", "late": "closed", "early": "not_open_yet"}


def _left(kid: dict[str, Any]) -> int | None:
    """Minutes that can be used. A pause keeps the count; closed or finished is 0."""
    if kid["reason"] in ("done", "late", "early"):
        return 0
    return None if kid["left"] is None else kid["left"] // 60


@dataclass(frozen=True, kw_only=True)
class CubbySensorDescription(SensorEntityDescription):
    """Says how to read one value."""

    value: Callable[[dict[str, Any]], int | str | None]


MINUTES: dict[str, Any] = {
    "device_class": SensorDeviceClass.DURATION,
    "native_unit_of_measurement": UnitOfTime.MINUTES,
    "suggested_display_precision": 0,
}
SENSORS = (
    CubbySensorDescription(
        key="time_left", translation_key="time_left", state_class=SensorStateClass.MEASUREMENT, value=_left, **MINUTES
    ),
    CubbySensorDescription(
        key="time_used",
        translation_key="time_used",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value=lambda kid: kid["used"] // 60,
        **MINUTES,
    ),
    CubbySensorDescription(
        key="learning_time",
        translation_key="learning_time",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value=lambda kid: kid["learned"] // 60,
        **MINUTES,
    ),
    CubbySensorDescription(
        key="status",
        translation_key="status",
        device_class=SensorDeviceClass.ENUM,
        options=list(STATUS.values()),
        value=lambda kid: STATUS.get(kid["reason"]),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: CubbyConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add sensors for each child."""
    add_for_each_kid(entry, async_add_entities, lambda c, kid: [CubbySensor(c, kid, d) for d in SENSORS])


class CubbySensor(CubbyEntity, SensorEntity):
    """One value for one child."""

    entity_description: CubbySensorDescription

    @property
    def native_value(self) -> int | str | None:
        return self.entity_description.value(self.kid)
