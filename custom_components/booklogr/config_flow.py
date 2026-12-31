"""Setting up. The add-on announces itself, so there is nothing to type."""

from collections.abc import Mapping
from typing import Any, override

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PORT, CONF_TOKEN
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.hassio import HassioServiceInfo
import probatio

from .client import BookLogr, BookLogrError, WrongToken
from .const import DOMAIN, NAME

BY_HAND = probatio.Schema(
    {
        probatio.Required(CONF_HOST): str,
        probatio.Required(CONF_PORT, default=8100): probatio.Coerce(int),
        probatio.Required(probatio.Secret(CONF_TOKEN)): str,
    }
)


class BookLogrConfigFlow(ConfigFlow, domain=DOMAIN):
    """Connect to the add-on."""

    VERSION = 1
    _found: dict[str, Any]

    async def _problem(self, where: Mapping[str, Any]) -> dict[str, str]:
        try:
            await BookLogr(async_get_clientsession(self.hass), where[CONF_HOST], where[CONF_PORT], where[CONF_TOKEN]).fields()
        except WrongToken:
            return {"base": "invalid_auth"}
        except BookLogrError:
            return {"base": "cannot_connect"}
        return {}

    @override
    async def async_step_hassio(self, discovery_info: HassioServiceInfo) -> ConfigFlowResult:
        """Handle the add-on's announcement, which it makes each time it starts."""
        self._found = {key: discovery_info.config[key] for key in (CONF_HOST, CONF_PORT, CONF_TOKEN)}
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured(updates=self._found)
        return await self.async_step_hassio_confirm()

    async def async_step_hassio_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask before connecting."""
        errors: dict[str, str] = {}
        if user_input is not None and not (errors := await self._problem(self._found)):
            return self.async_create_entry(title=NAME, data=self._found)
        return self.async_show_form(step_id="hassio_confirm", errors=errors)

    @override
    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Connect by hand, when the add-on wasn't found."""
        errors: dict[str, str] = {}
        if user_input is not None and not (errors := await self._problem(user_input)):
            await self.async_set_unique_id(DOMAIN)
            self._abort_if_unique_id_configured(updates=user_input)
            return self.async_create_entry(title=NAME, data=user_input)
        return self.async_show_form(step_id="user", data_schema=self.add_suggested_values_to_schema(BY_HAND, user_input), errors=errors)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """The token changed, and the add-on hasn't announced the new one."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the new token."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None and not (errors := await self._problem({**entry.data, **user_input})):
            return self.async_update_reload_and_abort(entry, data_updates=user_input)
        return self.async_show_form(
            step_id="reauth_confirm", data_schema=probatio.Schema({probatio.Required(probatio.Secret(CONF_TOKEN)): str}), errors=errors
        )
