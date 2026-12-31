import logging
import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    DOMAIN,
    CONF_EMAIL,
    CONF_PASSWORD,
    CONF_UPDATE_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    CONF_ENABLE_REMOTE_CONTROLS,
    DEFAULT_ENABLE_REMOTE_CONTROLS,
    CONF_SERVER,
    CONF_CUSTOM_SERVER_URL,
    SERVER_INTERNATIONAL,
    SERVER_EUROPE,
    DEFAULT_SERVER,
    resolve_node_code,
    resolve_server_url,
    resolve_entry_server_url,
)
from .api import (
    FelicityAuthError,
    FelicityServerRegionError,
    FelicitySolarAPI,
)

_LOGGER = logging.getLogger(__name__)

SERVER_SELECTOR = selector.SelectSelector(
    selector.SelectSelectorConfig(
        options=[SERVER_INTERNATIONAL, SERVER_EUROPE],
        mode=selector.SelectSelectorMode.DROPDOWN,
        translation_key="server",
    )
)

CUSTOM_URL_SELECTOR = selector.TextSelector(
    selector.TextSelectorConfig(type=selector.TextSelectorType.URL)
)

DATA_SCHEMA = vol.Schema({
    vol.Required(CONF_EMAIL): selector.TextSelector(
        selector.TextSelectorConfig(type=selector.TextSelectorType.EMAIL)
    ),
    vol.Required(CONF_PASSWORD): selector.TextSelector(
        selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
    ),
    vol.Required(CONF_SERVER, default=DEFAULT_SERVER): SERVER_SELECTOR,
    vol.Optional(CONF_CUSTOM_SERVER_URL, default=""): CUSTOM_URL_SELECTOR,
})


async def _validate_credentials(
    hass, email: str, password: str, base_url: str, node_code: str | None = None
) -> str | None:
    """Validate credentials against the target server, returning an error key or None on success."""
    session = async_get_clientsession(hass)
    try:
        api = FelicitySolarAPI(email, password, session, base_url=base_url, node_code=node_code)
        await api.initialize()
        return None
    except FelicityServerRegionError as err:
        _LOGGER.error("Server region mismatch for %s on %s: %s", email, base_url, err)
        return "wrong_server"
    except FelicityAuthError as err:
        _LOGGER.error("Authentication failed for %s on %s: %s", email, base_url, err)
        return "invalid_auth"
    except (aiohttp.ClientError, TimeoutError) as err:
        _LOGGER.error("Connection error for %s on %s: %s", email, base_url, err)
        return "cannot_connect"
    except Exception as err:
        _LOGGER.error("Unexpected error authenticating %s on %s: %s", email, base_url, err)
        return "unknown"


class FelicitySolarConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Felicity Solar."""
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry):
        """Get the options flow for this handler."""
        return FelicitySolarOptionsFlowHandler()

    async def async_step_user(self, user_input=None):
        """Handle the initial setup step."""
        errors = {}

        if user_input is not None:
            email = user_input[CONF_EMAIL].strip()
            password = user_input[CONF_PASSWORD]
            server = user_input.get(CONF_SERVER, DEFAULT_SERVER)
            custom_url = (user_input.get(CONF_CUSTOM_SERVER_URL) or "").strip()

            try:
                base_url = resolve_server_url(server, custom_url)
            except ValueError:
                errors["base"] = "invalid_server_url"
            else:
                await self.async_set_unique_id(email.lower())
                self._abort_if_unique_id_configured()
                node_code = resolve_node_code(server, base_url)
                error_key = await _validate_credentials(self.hass, email, password, base_url, node_code)
                if error_key is None:
                    entry_data = {
                        CONF_EMAIL: email,
                        CONF_PASSWORD: password,
                        CONF_SERVER: server,
                        CONF_CUSTOM_SERVER_URL: custom_url,
                    }
                    return self.async_create_entry(
                        title=email,
                        data=entry_data,
                    )
                errors["base"] = error_key

        return self.async_show_form(
            step_id="user",
            data_schema=DATA_SCHEMA,
            errors=errors,
        )

    async def async_step_reauth(self, entry_data=None):
        """Perform reauth upon an authentication error."""
        self._reauth_entry = self.hass.config_entries.async_get_entry(self.context.get("entry_id"))
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        """Dialog that informs the user that reauth is required."""
        errors = {}
        if not hasattr(self, "_reauth_entry") or self._reauth_entry is None:
            self._reauth_entry = self.hass.config_entries.async_get_entry(self.context.get("entry_id"))

        entry = self._reauth_entry
        email = entry.data.get(CONF_EMAIL, "") if entry else ""
        current_server = (
            entry.options[CONF_SERVER]
            if entry and CONF_SERVER in entry.options
            else (entry.data.get(CONF_SERVER, DEFAULT_SERVER) if entry else DEFAULT_SERVER)
        )
        current_custom_url = (
            entry.options[CONF_CUSTOM_SERVER_URL]
            if entry and CONF_CUSTOM_SERVER_URL in entry.options
            else (entry.data.get(CONF_CUSTOM_SERVER_URL, "") if entry else "")
        )

        if user_input is not None and entry:
            new_password = user_input[CONF_PASSWORD]
            server = user_input.get(CONF_SERVER, current_server)
            custom_url = (user_input.get(CONF_CUSTOM_SERVER_URL) or "").strip()

            try:
                base_url = resolve_server_url(server, custom_url)
            except ValueError:
                errors["base"] = "invalid_server_url"
            else:
                node_code = resolve_node_code(server, base_url)
                error_key = await _validate_credentials(self.hass, email, new_password, base_url, node_code)
                if error_key is None:
                    updated_data = {
                        **entry.data,
                        CONF_PASSWORD: new_password,
                        CONF_SERVER: server,
                        CONF_CUSTOM_SERVER_URL: custom_url,
                    }
                    updated_options = dict(entry.options)
                    if CONF_SERVER in updated_options or CONF_CUSTOM_SERVER_URL in updated_options:
                        updated_options[CONF_SERVER] = server
                        updated_options[CONF_CUSTOM_SERVER_URL] = custom_url
                    coordinator = self.hass.data.get(DOMAIN, {}).get(entry.entry_id)
                    if coordinator is not None:
                        # Prevent async_update_options listener from triggering a duplicate reload
                        coordinator._reauth_reloading = True
                    self.hass.config_entries.async_update_entry(
                        entry,
                        data=updated_data,
                        options=updated_options,
                    )
                    await self.hass.config_entries.async_reload(entry.entry_id)
                    return self.async_abort(reason="reauth_successful")
                errors["base"] = error_key

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({
                vol.Required(CONF_PASSWORD): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                ),
                vol.Required(CONF_SERVER, default=current_server): SERVER_SELECTOR,
                vol.Optional(CONF_CUSTOM_SERVER_URL, default=current_custom_url): CUSTOM_URL_SELECTOR,
            }),
            description_placeholders={"email": email},
            errors=errors,
        )


class FelicitySolarOptionsFlowHandler(config_entries.OptionsFlow):
    """Handle options flow for Felicity Solar."""

    async def async_step_init(self, user_input=None):
        """Manage the options."""
        errors = {}
        entry = self.config_entry

        current_interval = entry.options.get(
            CONF_UPDATE_INTERVAL,
            entry.data.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL),
        )
        current_server = (
            entry.options[CONF_SERVER]
            if CONF_SERVER in entry.options
            else entry.data.get(CONF_SERVER, DEFAULT_SERVER)
        )
        current_custom_url = (
            (entry.options[CONF_CUSTOM_SERVER_URL] or "")
            if CONF_CUSTOM_SERVER_URL in entry.options
            else (entry.data.get(CONF_CUSTOM_SERVER_URL) or "")
        )
        current_enable_controls = bool(
            entry.options.get(CONF_ENABLE_REMOTE_CONTROLS, DEFAULT_ENABLE_REMOTE_CONTROLS)
        )

        if user_input is not None:
            server = user_input.get(CONF_SERVER, current_server)
            custom_url = (user_input.get(CONF_CUSTOM_SERVER_URL) or "").strip()
            new_interval = user_input.get(CONF_UPDATE_INTERVAL, current_interval)
            enable_controls = bool(
                user_input.get(CONF_ENABLE_REMOTE_CONTROLS, current_enable_controls)
            )

            try:
                new_base_url = resolve_server_url(server, custom_url)
            except ValueError:
                errors["base"] = "invalid_server_url"
            else:
                old_base_url = resolve_entry_server_url(entry.data, entry.options)
                new_node_code = resolve_node_code(server, new_base_url)
                old_node_code = resolve_node_code(current_server, old_base_url)
                error_key = None
                if new_base_url != old_base_url or new_node_code != old_node_code:
                    error_key = await _validate_credentials(
                        self.hass,
                        entry.data[CONF_EMAIL],
                        entry.data[CONF_PASSWORD],
                        new_base_url,
                        new_node_code,
                    )
                if error_key is None:
                    normalized_options = {
                        CONF_UPDATE_INTERVAL: new_interval,
                        CONF_SERVER: server,
                        CONF_CUSTOM_SERVER_URL: custom_url,
                        CONF_ENABLE_REMOTE_CONTROLS: enable_controls,
                    }
                    return self.async_create_entry(title="", data=normalized_options)
                errors["base"] = error_key

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Required(CONF_UPDATE_INTERVAL, default=current_interval): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=10,
                        max=600,
                        step=5,
                        unit_of_measurement="s",
                        mode=selector.NumberSelectorMode.BOX,
                    )
                ),
                vol.Required(CONF_SERVER, default=current_server): SERVER_SELECTOR,
                vol.Optional(CONF_CUSTOM_SERVER_URL, default=current_custom_url): CUSTOM_URL_SELECTOR,
                vol.Optional(CONF_ENABLE_REMOTE_CONTROLS, default=current_enable_controls): selector.BooleanSelector(),
            }),
            errors=errors,
        )
