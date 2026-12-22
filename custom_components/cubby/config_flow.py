"""Set up Cubby from the UI."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from yarl import URL

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_TOKEN, CONF_URL
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import CubbyAuthError, CubbyClient, CubbyError, CubbyOutdatedError
from .const import CONF_MINUTES, CONF_NOTIFY, CONF_VIEW_URL, DEFAULT_MINUTES, DOMAIN, NOTIFY_DEFAULTS, NOTIFY_TYPES

TOKEN = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
SCHEMA = vol.Schema(
    {
        vol.Required(CONF_URL): TextSelector(TextSelectorConfig(type=TextSelectorType.URL)),
        vol.Required(CONF_TOKEN): TOKEN,
    }
)


def _origin(value: str) -> str | None:
    """Keep just https://host[:port], so a pasted /parent link works too."""
    try:
        url = URL(value.strip())
        return str(url.origin()) if url.scheme in ("http", "https") and url.host else None
    except ValueError:
        return None


class CubbyConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle setup, a changed address and a changed token."""

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> CubbyOptionsFlow:
        """Notifications are set in Configure."""
        return CubbyOptionsFlow()

    async def _check(self, url: str, token: str) -> tuple[str, dict[str, str]]:
        try:
            data = await CubbyClient(async_get_clientsession(self.hass), url, token.strip()).get()
        except CubbyAuthError:
            return "", {"base": "invalid_auth"}
        except CubbyOutdatedError:
            return "", {"base": "outdated"}
        except CubbyError:
            return "", {"base": "cannot_connect"}
        return data.get("site") or "Cubby", {}

    async def _form(self, step: str, user_input: dict[str, Any] | None, current: Mapping[str, Any]) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            url = _origin(user_input[CONF_URL])
            if not url:
                errors[CONF_URL] = "invalid_url"
            else:
                title, errors = await self._check(url, user_input[CONF_TOKEN])
                if not errors:
                    data = {CONF_URL: url, CONF_TOKEN: user_input[CONF_TOKEN].strip()}
                    if step == "reconfigure":
                        entry = self._get_reconfigure_entry()
                        for other in self._async_current_entries():
                            if other.entry_id != entry.entry_id and other.data[CONF_URL] == url:
                                return self.async_abort(reason="already_configured")
                        return self.async_update_reload_and_abort(entry, data=data)
                    self._async_abort_entries_match({CONF_URL: url})
                    return self.async_create_entry(title=title, data=data)
        shown = {CONF_URL: (user_input or current).get(CONF_URL)}
        return self.async_show_form(
            step_id=step, data_schema=self.add_suggested_values_to_schema(SCHEMA, shown), errors=errors
        )

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """First setup."""
        return await self._form("user", user_input, {})

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Change the address or token."""
        return await self._form("reconfigure", user_input, self._get_reconfigure_entry().data)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """The token stopped working."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for a new token."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            _, errors = await self._check(entry.data[CONF_URL], user_input[CONF_TOKEN])
            if not errors:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_TOKEN: user_input[CONF_TOKEN].strip()}
                )
        return self.async_show_form(
            step_id="reauth_confirm", data_schema=vol.Schema({vol.Required(CONF_TOKEN): TOKEN}), errors=errors
        )


class CubbyOptionsFlow(OptionsFlow):
    """Which phones get notifications, and which kinds."""

    def _phones(self) -> list[SelectOptionDict]:
        """The Home Assistant app on each phone has its own notify action, which can show buttons."""
        names = sorted(n for n in self.hass.services.async_services_for_domain("notify") if n.startswith("mobile_app_"))
        chosen = self.config_entry.options.get(CONF_NOTIFY) or []
        names += [n for n in chosen if n not in names]      # keep a phone that's offline or was removed
        return [SelectOptionDict(value=n, label=n.removeprefix("mobile_app_").replace("_", " ").title()) for n in names]

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            view = (user_input.get(CONF_VIEW_URL) or "").strip()
            if view and not _origin(view):
                errors[CONF_VIEW_URL] = "invalid_url"
            else:
                user_input[CONF_VIEW_URL] = _origin(view) if view else ""
                user_input[CONF_MINUTES] = int(user_input.get(CONF_MINUTES) or DEFAULT_MINUTES)
                return self.async_create_entry(data=user_input)
        fields: dict[Any, Any] = {
            vol.Optional(CONF_NOTIFY): SelectSelector(
                SelectSelectorConfig(options=self._phones(), multiple=True, mode=SelectSelectorMode.LIST)
            ),
        }
        for kind in NOTIFY_TYPES:
            fields[vol.Optional(f"notify_{kind}")] = BooleanSelector()
        fields[vol.Optional(CONF_MINUTES)] = NumberSelector(
            NumberSelectorConfig(min=1, max=240, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="min")
        )
        fields[vol.Optional(CONF_VIEW_URL)] = TextSelector(TextSelectorConfig(type=TextSelectorType.URL))
        current = dict(self.config_entry.options)
        shown = {
            CONF_NOTIFY: current.get(CONF_NOTIFY, []),
            CONF_MINUTES: current.get(CONF_MINUTES, DEFAULT_MINUTES),
            CONF_VIEW_URL: current.get(CONF_VIEW_URL) or "",
            **{f"notify_{k}": current.get(f"notify_{k}", NOTIFY_DEFAULTS[k]) for k in NOTIFY_TYPES},
        }
        if user_input is not None:
            shown.update(user_input)
        return self.async_show_form(
            step_id="init", data_schema=self.add_suggested_values_to_schema(vol.Schema(fields), shown), errors=errors
        )
