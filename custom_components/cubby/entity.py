"""Shared base for Cubby entities."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity, EntityDescription
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import CubbyConfigEntry, CubbyCoordinator


def server_device(coordinator: CubbyCoordinator) -> DeviceInfo:
    """The Cubby server itself, as one device beside the children."""
    entry = coordinator.config_entry
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=coordinator.site,
        manufacturer="Cubby",
        model="Server",
        configuration_url=f"{entry.data['url']}/parent",
    )


class CubbyEntity(CoordinatorEntity[CubbyCoordinator]):
    """One entity belonging to one child."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: CubbyCoordinator, kid_id: int, description: EntityDescription) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self.kid_id = kid_id
        base = f"{coordinator.config_entry.entry_id}_{kid_id}"
        self._attr_unique_id = f"{base}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, base)},
            name=f"{self.kid['name']} Cubby",
            manufacturer="Cubby",
            model="Child profile",
            configuration_url=f"{coordinator.config_entry.data['url']}/parent",
        )

    @property
    def available(self) -> bool:
        return super().available and self.kid_id in self.coordinator.data

    @property
    def kid(self) -> dict[str, Any]:
        """The latest data for this child."""
        return self.coordinator.data[self.kid_id]


@callback
def add_for_each_kid(
    entry: CubbyConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
    build: Callable[[CubbyCoordinator, int], Iterable[Entity]],
) -> None:
    """Add entities for every child now, and for any added in Cubby later."""
    coordinator = entry.runtime_data
    known: set[int] = set()

    @callback
    def check() -> None:
        if not coordinator.last_update_success:
            return
        current = set(coordinator.data)
        new = current - known
        known.intersection_update(current)
        known.update(new)
        if new:
            async_add_entities([e for kid_id in sorted(new) for e in build(coordinator, kid_id)])

    check()
    entry.async_on_unload(coordinator.async_add_listener(check))
