"""Configure an account using the META system username."""

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.helpers import config_validation as cv

from . import DOMAIN, client_for, motor_id
from .api import LoginError, MetaError


class OraFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        return await self._credentials(user_input, None)

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        return await self._credentials(user_input, self._get_reauth_entry())

    async def _credentials(self, user_input, entry):
        errors = {}
        if user_input is not None:
            username = user_input[CONF_USERNAME].strip()
            unique = motor_id(username.casefold())
            await self.async_set_unique_id(unique)
            if entry:
                self._abort_if_unique_id_mismatch(reason="wrong_account")
            else:
                self._abort_if_unique_id_configured()
            data = {CONF_USERNAME: username, CONF_PASSWORD: user_input[CONF_PASSWORD]}
            if not username or not data[CONF_PASSWORD]:
                errors["base"] = "invalid_auth"
            else:
                client = client_for(self.hass, data)
                try:
                    motors = await client.dashboard()
                except LoginError:
                    errors["base"] = "invalid_auth"
                except MetaError:
                    errors["base"] = "cannot_connect"
                else:
                    if not motors:
                        errors["base"] = "no_devices"
                    else:
                        cache = self.hass.data.setdefault(DOMAIN, {})
                        cache[unique] = client

                        def expire():
                            if cache.get(unique) is client:
                                cache.pop(unique)

                        self.hass.loop.call_later(60, expire)
                        if entry:
                            return self.async_update_reload_and_abort(entry, data=data)
                        return self.async_create_entry(
                            title="Cherubini ORA WRX", data=data
                        )
        schema = vol.Schema(
            {
                vol.Required(CONF_USERNAME): str,
                vol.Required(CONF_PASSWORD): str,
            }
        )
        if entry:
            schema = self.add_suggested_values_to_schema(
                schema, {CONF_USERNAME: entry.data[CONF_USERNAME]}
            )
        return self.async_show_form(
            step_id="reauth_confirm" if entry else "user",
            data_schema=schema,
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return OraOptions()


class OraOptions(config_entries.OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        entry = self.config_entry
        choices = {motor_id(k): v.name for k, v in entry.runtime_data.data.items()}
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        "inverted", default=entry.options.get("inverted", [])
                    ): cv.multi_select(choices)
                }
            ),
        )
