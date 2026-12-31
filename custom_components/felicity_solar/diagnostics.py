"""Diagnostics support for Felicity Solar integration."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN, resolve_entry_node_code, resolve_entry_server_url

_LOGGER = logging.getLogger(__name__)

REDACTED = "**REDACTED**"

SENSITIVE_KEYS: frozenset[str] = frozenset(
    {
        "password",
        "email",
        "username",
        "user_name",
        "userid",
        "orgid",
        "orgname",
        "orgcode",
        "plantname",
        "plantaddress",
        "alias",
        "phone",
        "mobile",
        "address",
        "bearer",
        "bearer_token",
        "refresh_token",
        "refreshtoken",
        "token",
        "authorization",
    }
)


def _redact(value: Any) -> Any:
    """Recursively redact sensitive keys without mutating the input."""
    if isinstance(value, dict):
        return {
            key: REDACTED if str(key).lower() in SENSITIVE_KEYS else _redact(val)
            for key, val in value.items()
        }
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> dict[str, Any]:
    """Return diagnostics for a Felicity Solar config entry with secrets redacted."""
    coordinator = hass.data.get(DOMAIN, {}).get(entry.entry_id)

    user_info: dict[str, Any] = {}
    has_openapi_permissions = None
    has_shine_control = None
    devices_summary: list[dict[str, Any]] = []
    plants_summary: list[dict[str, Any]] = []

    if coordinator is not None:
        api = getattr(coordinator, "api", None)
        if api is not None:
            has_openapi_permissions = getattr(api, "has_openapi_permissions", None)
            has_shine_control = getattr(api, "has_shine_control", None)
            get_user_info = getattr(api, "get_user_info", None)
            if callable(get_user_info) and has_openapi_permissions is not False:
                try:
                    fetched = await get_user_info()
                    if isinstance(fetched, dict):
                        user_info = fetched
                except Exception as err:
                    _LOGGER.debug("Failed to fetch user info for diagnostics: %s", err)
                    user_info = {}

        for device_sn, info in (coordinator.data or {}).items():
            devices_summary.append(
                {
                    "serialNumber": device_sn,
                    "type": str(info.get("type")),
                    "productTypeEnum": info.get("productTypeEnum"),
                    "modelName": info.get("modelName"),
                    "alias": info.get("alias"),
                    "firmwareVersion": info.get("firmwareVersion"),
                    "typeCode": info.get("typeCode"),
                    "subTypeCode": info.get("subTypeCode"),
                    "plantId": info.get("plantId"),
                    "settingsCount": len(info.get("settings") or {}),
                    "mappedShineKeys": getattr(api, "_shine_key_map", {}).get(device_sn, {}) if api is not None else {},
                    "settingParamsCount": len(info.get("settingParams") or []),
                }
            )

        for plant_id, plant in (getattr(coordinator, "plants", None) or {}).items():
            plants_summary.append(
                {
                    "plantId": plant_id,
                    "plantName": plant.get("plantName"),
                    "timeZone": plant.get("timeZone"),
                    "plantAuthority": plant.get("plantAuthority"),
                }
            )

    return {
        "entry": {
            "entry_id": entry.entry_id,
            "data": _redact(dict(entry.data)),
            "options": _redact(dict(entry.options)),
            "resolved_base_url": resolve_entry_server_url(entry.data, entry.options),
            "resolved_node_code": resolve_entry_node_code(entry.data, entry.options),
        },
        "api": {
            "has_openapi_permissions": has_openapi_permissions,
            "has_shine_control": has_shine_control,
            "user_info": _redact(user_info),
        },
        "devices": _redact(devices_summary),
        "plants": _redact(plants_summary),
    }
