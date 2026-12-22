"""Time and status sensors."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import CATEGORIES, has_category
from .coordinator import CubbyConfigEntry, CubbyCoordinator
from .entity import CubbyEntity, add_for_each_kid, server_device

PARALLEL_UPDATES = 0
STATUS = {
    "ok": "open",
    "paused": "paused",
    "done": "time_up",
    "late": "closed",
    "early": "not_open_yet",
    "rest": "on_a_break",
}
USING = ("nothing", *CATEGORIES)


def _left(kid: dict[str, Any]) -> int | None:
    """Minutes that can be used. A pause keeps the count; closed, finished or on a break is 0."""
    if kid["reason"] in ("done", "late", "early", "rest"):
        return 0
    return None if kid["left"] is None else kid["left"] // 60


@dataclass(frozen=True, kw_only=True)
class CubbySensorDescription(SensorEntityDescription):
    """Says how to read one value."""

    value: Callable[[dict[str, Any]], int | str | None]
    attrs: Callable[[dict[str, Any]], dict[str, Any] | None] = lambda kid: None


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
        attrs=lambda kid: {"history": {d: round(sum(c.values())) for d, c in kid.get("history", {}).items()}}
        if "history" in kid
        else None,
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


def _category(category: str) -> CubbySensorDescription:
    """Minutes today in one category, with the last 7 days as an attribute."""

    def value(kid: dict[str, Any]) -> int:
        if category == "learning" and "cats" not in kid:      # older Cubby servers
            return kid["learned"] // 60
        return kid["cats"][category] // 60

    def attrs(kid: dict[str, Any]) -> dict[str, Any] | None:
        if "history" not in kid:
            return None
        return {"history": {d: round(c.get(category, 0)) for d, c in kid["history"].items()}}

    # "learning_time" keeps its old key so existing entities and their history stay.
    return CubbySensorDescription(
        key=f"{category}_time",
        translation_key=f"{category}_time",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value=value,
        attrs=attrs,
        **MINUTES,
    )


REST_LEFT = CubbySensorDescription(
    key="break_left",
    translation_key="break_left",
    state_class=SensorStateClass.MEASUREMENT,
    value=lambda kid: -(-kid["rest_left"] // 60),
    **MINUTES,
)
def _since(kid: dict[str, Any]) -> dict[str, Any] | None:
    now = kid.get("now")
    if not now:
        return None
    return {"tile": now.get("tile"), "category": now.get("category"),
            "since": dt_util.utc_from_timestamp(now["since"]).isoformat() if now.get("since") else None}


# The game, lesson, film or video open now, by its own title where Cubby knows it.
PLAYING_NOW = CubbySensorDescription(
    key="now",
    translation_key="now",
    value=lambda kid: (kid.get("now") or {}).get("title") or "Nothing",
    attrs=_since,
)
USING_NOW = CubbySensorDescription(
    key="using",
    translation_key="using",
    device_class=SensorDeviceClass.ENUM,
    options=list(USING),
    value=lambda kid: kid.get("watching") or "nothing",
)


async def async_setup_entry(
    hass: HomeAssistant, entry: CubbyConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add sensors for each child."""

    def build(coordinator: CubbyCoordinator, kid_id: int) -> list[CubbySensor]:
        kid = coordinator.data[kid_id]
        descriptions = list(SENSORS)
        if "cats" in kid:
            descriptions += [_category(c) for c in CATEGORIES if has_category(coordinator.features, c)]
            descriptions += [REST_LEFT, USING_NOW]
        if "now" in kid:                # newer servers only
            descriptions.append(PLAYING_NOW)
        else:
            descriptions.append(_category("learning"))
        return [CubbySensor(coordinator, kid_id, d) for d in descriptions]

    add_for_each_kid(entry, async_add_entities, build)
    coordinator = entry.runtime_data
    server = [CubbyWaiting(coordinator, "requests")]
    if coordinator.waiting_devices is not None:        # older servers don't list them
        server.append(CubbyWaiting(coordinator, "devices_waiting"))
    async_add_entities(server)


class CubbySensor(CubbyEntity, SensorEntity):
    """One value for one child."""

    entity_description: CubbySensorDescription

    @property
    def native_value(self) -> int | str | None:
        return self.entity_description.value(self.kid)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        return self.entity_description.attrs(self.kid)


class CubbyWaiting(CoordinatorEntity[CubbyCoordinator], SensorEntity):
    """On the server device: how many things wait for a grown-up, with the list as an attribute."""

    _attr_has_entity_name = True
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: CubbyCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._key = key
        self._attr_translation_key = key
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{key}"
        self._attr_device_info = server_device(coordinator)

    @property
    def _items(self) -> list[dict[str, Any]]:
        if self._key == "requests":
            return self.coordinator.requests
        return self.coordinator.waiting_devices or []

    @property
    def native_value(self) -> int:
        return len(self._items)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if self._key == "requests":
            return {"items": [{"id": r.get("id"), "child": r.get("name"), "kind": r.get("kind"),
                               "title": r.get("title"), "about": r.get("about")} for r in self._items]}
        return {"items": [{"id": d.get("id"), "code": d.get("code"), "kind": d.get("kind"),
                           "where": d.get("where")} for d in self._items]}
