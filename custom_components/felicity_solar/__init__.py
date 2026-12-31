import logging
from datetime import timedelta
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.helpers.service import async_register_admin_service

from .api import get_token_store, is_forbidden_setting_key
from .const import (
    DOMAIN,
    CONF_EMAIL,
    CONF_PASSWORD,
    CONF_UPDATE_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    CONF_ENABLE_REMOTE_CONTROLS,
    DEFAULT_ENABLE_REMOTE_CONTROLS,
    resolve_entry_node_code,
    resolve_entry_server_url,
)
from .coordinator import FelicitySolarCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [
    Platform.SENSOR,
    Platform.SELECT,
    Platform.NUMBER,
    Platform.SWITCH,
]

SERVICE_SET_SETTING = "set_device_setting"
SERVICE_SET_ECO_RULE = "set_eco_rule"
SERVICE_QUERY_ENERGY = "query_energy_data"
SERVICE_QUERY_PLANT_ENERGY = "query_plant_energy_data"
SERVICE_QUERY_HISTORY = "query_history_data"


def _get_coordinator_for_device(hass: HomeAssistant, device_sn: str) -> FelicitySolarCoordinator | None:
    domain_data = hass.data.get(DOMAIN, {})
    for coordinator in domain_data.values():
        if isinstance(coordinator, FelicitySolarCoordinator):
            if coordinator.data and device_sn in coordinator.data:
                return coordinator
            if device_sn in coordinator.api.get_devices_serial_numbers():
                return coordinator
    for coordinator in domain_data.values():
        if isinstance(coordinator, FelicitySolarCoordinator):
            return coordinator
    return None


def _get_coordinator_for_plant(hass: HomeAssistant, plant_id: str) -> FelicitySolarCoordinator | None:
    domain_data = hass.data.get(DOMAIN, {})
    coordinators = [c for c in domain_data.values() if isinstance(c, FelicitySolarCoordinator)]
    for coordinator in coordinators:
        plants = getattr(coordinator, "plants", None) or {}
        if str(plant_id) in plants:
            return coordinator
    if len(coordinators) == 1:
        return coordinators[0]
    return None


def _parse_int_field(value, default: int) -> int | None:
    """Safely parse an integer service parameter, returning None on invalid input."""
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (ValueError, TypeError):
        return None


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Felicity Solar from a config entry."""
    _LOGGER.info("Setting up Felicity Solar integration for %s", entry.data.get(CONF_EMAIL, "unknown"))
    hass.data.setdefault(DOMAIN, {})

    # Extract the data saved by config_flow.py (prioritizing options flow for update_interval)
    email = entry.data[CONF_EMAIL]
    password = entry.data[CONF_PASSWORD]
    update_interval = int(entry.options.get(CONF_UPDATE_INTERVAL, entry.data.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL)))
    base_url = resolve_entry_server_url(entry.data, entry.options)
    node_code = resolve_entry_node_code(entry.data, entry.options)

    _LOGGER.info("Update interval set to %d seconds (server=%s, node=%s)", update_interval, base_url, node_code)

    # Boot up the background worker
    coordinator = FelicitySolarCoordinator(
        hass=hass,
        email=email,
        password=password,
        update_interval=update_interval,
        base_url=base_url,
        node_code=node_code,
        entry_id=entry.entry_id,
    )
    coordinator.enable_remote_controls = bool(
        entry.options.get(CONF_ENABLE_REMOTE_CONTROLS, DEFAULT_ENABLE_REMOTE_CONTROLS)
    )

    # Listen for options changes (update interval adjustment)
    entry.async_on_unload(entry.add_update_listener(async_update_options))

    # Fetch the very first batch of data before creating the entities
    await coordinator.async_config_entry_first_refresh()

    # Store the coordinator in memory
    hass.data[DOMAIN][entry.entry_id] = coordinator

    _LOGGER.info(
        "First refresh complete, found %d device(s), forwarding setup to platforms",
        len(coordinator.data) if coordinator.data else 0,
    )

    # Forward setup to all platforms
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Register custom Home Assistant services
    async def async_handle_set_setting(call: ServiceCall):
        raw_sn = call.data.get("device_sn")
        if raw_sn is None or not str(raw_sn).strip():
            return {"success": False, "error": "device_sn is required"}
        device_sn = str(raw_sn).strip()
        params = call.data.get("params")
        if not isinstance(params, dict) or not params:
            return {"success": False, "error": "params must be a non-empty object"}
        for key in params:
            if is_forbidden_setting_key(key):
                _LOGGER.warning(
                    "Refusing forbidden parameter '%s' in %s for device %s",
                    key,
                    SERVICE_SET_SETTING,
                    device_sn,
                )
                return {"success": False, "error": f"Parameter '{key}' is not allowed"}
        coord = _get_coordinator_for_device(hass, device_sn)
        if not coord:
            _LOGGER.error("Coordinator not found for device %s", device_sn)
            return {"success": False, "error": "Device coordinator not found"}
        success = await coord.api.set_device_setting(device_sn, params)
        if success:
            await coord.async_request_refresh()
        return {"success": success}

    async def async_handle_set_eco_rule(call: ServiceCall):
        raw_sn = call.data.get("device_sn")
        if raw_sn is None or not str(raw_sn).strip():
            return {"success": False, "error": "device_sn is required"}
        device_sn = str(raw_sn).strip()
        rule_index = _parse_int_field(call.data.get("rule_index"), default=1)
        if rule_index is None or not 1 <= rule_index <= 10:
            _LOGGER.error("Invalid eco rule_index %s for device %s (expected 1..10)", call.data.get("rule_index"), device_sn)
            return {"success": False, "error": "rule_index must be an integer between 1 and 10"}
        coord = _get_coordinator_for_device(hass, device_sn)
        if not coord:
            _LOGGER.error("Coordinator not found for device %s", device_sn)
            return {"success": False, "error": "Device coordinator not found"}
        if coord.api.has_openapi_permissions is False:
            _LOGGER.warning(
                "Refusing ECO rule write for device %s: ECO rules require Felicity OpenAPI access",
                device_sn,
            )
            return {
                "success": False,
                "error": "ECO rules require Felicity OpenAPI access and are not supported over the Shine portal fallback",
            }

        rule_dict = {}
        for field in ["rule_mode", "start_time", "stop_time", "power", "soc", "voltage", "start_day", "stop_day", "days_of_effective_week"]:
            if field in call.data:
                camel_field = "".join(word.capitalize() if i > 0 else word for i, word in enumerate(field.split("_")))
                if field == "rule_mode":
                    try:
                        rule_dict[camel_field] = int(call.data[field])
                    except (ValueError, TypeError):
                        rule_dict[camel_field] = call.data[field]
                else:
                    rule_dict[camel_field] = call.data[field]

        success = await coord.api.set_device_setting(device_sn, {f"ecoRule{rule_index}": rule_dict})
        if success:
            await coord.async_request_refresh()
        return {"success": success}

    async def async_handle_query_energy(call: ServiceCall):
        raw_sn = call.data.get("device_sn")
        if raw_sn is None or not str(raw_sn).strip():
            return {"error": "device_sn is required"}
        device_sn = str(raw_sn).strip()
        time_dim = str(call.data.get("time_dimension", "day"))
        date_str = call.data.get("date_str")
        page_num = _parse_int_field(call.data.get("page_num"), default=1)
        page_size = _parse_int_field(call.data.get("page_size"), default=10)
        if page_num is None or page_size is None:
            return {"error": "page_num and page_size must be valid integers"}
        coord = _get_coordinator_for_device(hass, device_sn)
        if not coord:
            _LOGGER.error("Coordinator not found for device %s", device_sn)
            return {"error": "Device coordinator not found"}
        return await coord.api.get_device_energy_data(
            device_sn,
            time_dimension=time_dim,
            date_str=date_str,
            page_num=page_num,
            page_size=page_size,
        )

    async def async_handle_query_plant_energy(call: ServiceCall):
        raw_plant = call.data.get("plant_id")
        if raw_plant is None or not str(raw_plant).strip():
            return {"error": "plant_id is required"}
        plant_id = str(raw_plant).strip()
        time_dim = str(call.data.get("time_dimension", "day"))
        date_str = call.data.get("date_str")
        start_time = call.data.get("start_time")
        end_time = call.data.get("end_time")
        page_num = _parse_int_field(call.data.get("page_num"), default=1)
        page_size = _parse_int_field(call.data.get("page_size"), default=10)
        if page_num is None or page_size is None:
            return {"error": "page_num and page_size must be valid integers"}
        if bool(start_time) != bool(end_time):
            return {"error": "start_time and end_time must be provided together"}
        if date_str and (start_time or end_time):
            return {"error": "date_str and start_time/end_time are mutually exclusive"}
        coord = _get_coordinator_for_plant(hass, plant_id)
        if not coord:
            _LOGGER.error("Coordinator not found for plant %s", plant_id)
            return {"error": "Plant coordinator not found"}
        return await coord.api.get_plant_energy_data(
            plant_id,
            time_dimension=time_dim,
            date_str=date_str,
            page_num=page_num,
            page_size=page_size,
            start_time=start_time,
            end_time=end_time,
        )

    async def async_handle_query_history(call: ServiceCall):
        raw_sn = call.data.get("device_sn")
        if raw_sn is None or not str(raw_sn).strip():
            return {"error": "device_sn is required"}
        device_sn = str(raw_sn).strip()
        date_str = call.data.get("date_str")
        page_num = _parse_int_field(call.data.get("page_num"), default=1)
        page_size = _parse_int_field(call.data.get("page_size"), default=10)
        if page_num is None or page_size is None:
            return {"error": "page_num and page_size must be valid integers"}
        coord = _get_coordinator_for_device(hass, device_sn)
        if not coord:
            _LOGGER.error("Coordinator not found for device %s", device_sn)
            return {"error": "Device coordinator not found"}
        return await coord.api.get_device_history_data(
            device_sn,
            date_str=date_str,
            page_num=page_num,
            page_size=page_size,
        )

    if not hass.services.has_service(DOMAIN, SERVICE_SET_SETTING):
        async_register_admin_service(
            hass,
            DOMAIN,
            SERVICE_SET_SETTING,
            async_handle_set_setting,
            supports_response=SupportsResponse.OPTIONAL,
        )
    if not hass.services.has_service(DOMAIN, SERVICE_SET_ECO_RULE):
        hass.services.async_register(
            DOMAIN,
            SERVICE_SET_ECO_RULE,
            async_handle_set_eco_rule,
            supports_response=SupportsResponse.OPTIONAL,
        )
    if not hass.services.has_service(DOMAIN, SERVICE_QUERY_ENERGY):
        hass.services.async_register(
            DOMAIN,
            SERVICE_QUERY_ENERGY,
            async_handle_query_energy,
            supports_response=SupportsResponse.OPTIONAL,
        )
    if not hass.services.has_service(DOMAIN, SERVICE_QUERY_PLANT_ENERGY):
        hass.services.async_register(
            DOMAIN,
            SERVICE_QUERY_PLANT_ENERGY,
            async_handle_query_plant_energy,
            supports_response=SupportsResponse.OPTIONAL,
        )
    if not hass.services.has_service(DOMAIN, SERVICE_QUERY_HISTORY):
        hass.services.async_register(
            DOMAIN,
            SERVICE_QUERY_HISTORY,
            async_handle_query_history,
            supports_response=SupportsResponse.OPTIONAL,
        )

    _LOGGER.info("Felicity Solar integration setup complete with services registered")
    return True


async def async_update_options(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Update coordinator options or reload entry when the server URL changes."""
    coordinator = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if coordinator is not None and getattr(coordinator, "_reauth_reloading", False):
        coordinator._reauth_reloading = False
        return

    new_base_url = resolve_entry_server_url(entry.data, entry.options)
    new_node_code = resolve_entry_node_code(entry.data, entry.options)
    if not coordinator or not isinstance(coordinator, FelicitySolarCoordinator):
        _LOGGER.info("Coordinator not registered for entry %s; reloading integration", entry.entry_id)
        await hass.config_entries.async_reload(entry.entry_id)
        return

    new_enable_controls = bool(
        entry.options.get(CONF_ENABLE_REMOTE_CONTROLS, DEFAULT_ENABLE_REMOTE_CONTROLS)
    )
    if (
        getattr(coordinator.api, "base_url", None) != new_base_url
        or getattr(coordinator.api, "node_code", None) != new_node_code
        or getattr(coordinator, "enable_remote_controls", DEFAULT_ENABLE_REMOTE_CONTROLS) != new_enable_controls
    ):
        _LOGGER.info(
            "Felicity Solar server or remote control setting changed; reloading integration"
        )
        await hass.config_entries.async_reload(entry.entry_id)
        return

    new_interval = int(entry.options.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL))
    coordinator.update_interval = timedelta(seconds=new_interval)
    _LOGGER.info("Felicity Solar update interval dynamically changed to %d seconds", new_interval)
    await coordinator.async_request_refresh()


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry (e.g. if the user clicks Delete)."""
    _LOGGER.info("Unloading Felicity Solar integration for %s", entry.data.get(CONF_EMAIL, "unknown"))

    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        if not hass.data[DOMAIN]:
            for service in (
                SERVICE_SET_SETTING,
                SERVICE_SET_ECO_RULE,
                SERVICE_QUERY_ENERGY,
                SERVICE_QUERY_PLANT_ENERGY,
                SERVICE_QUERY_HISTORY,
            ):
                if hass.services.has_service(DOMAIN, service):
                    hass.services.async_remove(DOMAIN, service)
            hass.data.pop(DOMAIN, None)
            _LOGGER.info("All Felicity Solar instances unloaded; services removed")
        else:
            _LOGGER.info("Felicity Solar integration entry unloaded successfully")
    else:
        _LOGGER.warning("Failed to unload Felicity Solar integration")
    return unload_ok


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove stored token data when a config entry is deleted."""
    await get_token_store(hass, entry.entry_id).async_remove()
    _LOGGER.info("Removed Felicity Solar token store for entry %s", entry.entry_id)
