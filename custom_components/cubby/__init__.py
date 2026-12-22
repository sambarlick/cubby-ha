"""Cubby: parental controls for a self-hosted kids' games and learning site."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_DEVICE_ID, CONF_TOKEN, CONF_URL, Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .alerts import CubbyAlerts
from .api import CubbyClient, CubbyError
from .const import ATTR_MINUTES, DOMAIN, SERVICE_ADD_TIME, SERVICE_ANSWER_DEVICE, SERVICE_ANSWER_REQUEST
from .coordinator import CubbyConfigEntry, CubbyCoordinator

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.TIME,
    Platform.UPDATE,
]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

ADD_TIME_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_DEVICE_ID): vol.All(cv.ensure_list, [cv.string]),
        vol.Required(ATTR_MINUTES): vol.All(vol.Coerce(int), vol.Range(min=1, max=240)),
    }
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the add_time action."""

    async def add_time(call: ServiceCall) -> None:
        registry = dr.async_get(hass)
        targets: list[tuple[CubbyCoordinator, int]] = []
        for device_id in call.data[ATTR_DEVICE_ID]:
            device = registry.async_get(device_id)
            found = None
            for entry in hass.config_entries.async_entries(DOMAIN):
                if not device or entry.state is not ConfigEntryState.LOADED:
                    continue
                for kid_id in entry.runtime_data.data:
                    if (DOMAIN, f"{entry.entry_id}_{kid_id}") in device.identifiers:
                        found = (entry.runtime_data, kid_id)
            if not found:
                raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_a_child")
            targets.append(found)
        # Every target is checked before any time is added.
        for coordinator, kid_id in targets:
            await coordinator.run(kid_id, "bonus", minutes=call.data[ATTR_MINUTES])

    hass.services.async_register(DOMAIN, SERVICE_ADD_TIME, add_time, schema=ADD_TIME_SCHEMA)

    def server(call: ServiceCall) -> CubbyCoordinator:
        """The Cubby server to answer on: the one named, or the only one."""
        loaded = [e for e in hass.config_entries.async_entries(DOMAIN) if e.state is ConfigEntryState.LOADED]
        wanted = call.data.get("config_entry_id")
        if wanted:
            loaded = [e for e in loaded if e.entry_id == wanted]
        if len(loaded) != 1:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="which_server")
        return loaded[0].runtime_data

    async def answer(coordinator: CubbyCoordinator, verb: str, kind: str, item: int) -> None:
        try:
            await coordinator.alerts.answer(verb, kind, item)
        except CubbyError as err:
            raise HomeAssistantError(str(err)) from err

    async def answer_request(call: ServiceCall) -> None:
        coordinator = server(call)
        kind = coordinator.alerts.request_kind(call.data["request"])
        if not kind:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_waiting")
        await answer(coordinator, "YES" if call.data["answer"] == "yes" else "NO", kind, call.data["request"])

    async def answer_device(call: ServiceCall) -> None:
        coordinator = server(call)
        if not any(d.get("id") == call.data["device"] for d in coordinator.waiting_devices or []):
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_waiting")
        await answer(coordinator, "YES" if call.data["answer"] == "approve" else "NO", "device", call.data["device"])

    entry_field = {vol.Optional("config_entry_id"): cv.string}
    hass.services.async_register(DOMAIN, SERVICE_ANSWER_REQUEST, answer_request, schema=vol.Schema({
        vol.Required("request"): vol.Coerce(int), vol.Required("answer"): vol.In(("yes", "no")), **entry_field}))
    hass.services.async_register(DOMAIN, SERVICE_ANSWER_DEVICE, answer_device, schema=vol.Schema({
        vol.Required("device"): vol.Coerce(int), vol.Required("answer"): vol.In(("approve", "not_this_one")), **entry_field}))
    return True


async def async_setup_entry(hass: HomeAssistant, entry: CubbyConfigEntry) -> bool:
    """Connect to a Cubby server."""
    client = CubbyClient(async_get_clientsession(hass), entry.data[CONF_URL], entry.data[CONF_TOKEN])
    coordinator = CubbyCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    coordinator.alerts = CubbyAlerts(hass, entry, coordinator)
    await coordinator.alerts.async_start()
    entry.async_on_unload(entry.add_update_listener(_options_changed))
    return True


async def _options_changed(hass: HomeAssistant, entry: CubbyConfigEntry) -> None:
    """Configure was saved: start again with the new notification settings."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: CubbyConfigEntry) -> bool:
    """Disconnect from a Cubby server."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
