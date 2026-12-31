import logging
from dataclasses import dataclass
from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .api import DeviceTypeEnum

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class FelicitySelectDescription(SelectEntityDescription):
    """Description for Felicity Solar select entity."""
    options_map: dict[str, int]


SELECT_DESCRIPTIONS: tuple[FelicitySelectDescription, ...] = (
    FelicitySelectDescription(
        key="operatedMode",
        name="Work Mode",
        icon="mdi:solar-power",
        options=["General Mode", "Backup Mode", "Eco Mode", "Gen Mode"],
        options_map={
            "General Mode": 0,
            "Backup Mode": 1,
            "Eco Mode": 2,
            "Gen Mode": 3,
        },
    ),
    FelicitySelectDescription(
        key="energyPriority",
        name="Energy Priority",
        icon="mdi:priority-high",
        options=["Battery First", "Load First"],
        options_map={
            "Battery First": 0,
            "Load First": 1,
        },
    ),
    FelicitySelectDescription(
        key="zeroExportFunction",
        name="Zero Export Mode",
        icon="mdi:transmission-tower",
        options=["To Load", "To CT"],
        options_map={
            "To Load": 1,
            "To CT": 2,
        },
    ),
    FelicitySelectDescription(
        key="acOutputRatedFrequency",
        name="AC Output Frequency",
        icon="mdi:sine-wave",
        options=["50 Hz", "60 Hz"],
        options_map={
            "50 Hz": 0,
            "60 Hz": 1,
        },
    ),
    FelicitySelectDescription(
        key="batteryModel",
        name="Battery Model Type",
        icon="mdi:battery",
        options=["User Defined", "Lithium Battery", "FelicitySolar LPBF", "FelicitySolar LPBA"],
        options_map={
            "User Defined": 0,
            "Lithium Battery": 1,
            "FelicitySolar LPBF": 2,
            "FelicitySolar LPBA": 3,
        },
    ),
    # IVEM / IVBM / IVPM / IVCM / IVAM / IVPS / IVPA inverter family settings
    FelicitySelectDescription(
        key="outputPriority",
        name="Output Source Priority",
        icon="mdi:solar-power",
        options=["Utility First", "Solar First", "SBU Priority"],
        options_map={
            "Utility First": 0,
            "Solar First": 1,
            "SBU Priority": 2,
        },
    ),
    FelicitySelectDescription(
        key="chargingPriority",
        name="Charger Source Priority",
        icon="mdi:battery-charging",
        options=["Utility First", "Solar First", "Solar and Utility", "Only Solar"],
        options_map={
            "Utility First": 0,
            "Solar First": 1,
            "Solar and Utility": 2,
            "Only Solar": 3,
        },
    ),
    FelicitySelectDescription(
        key="mainsInputMode",
        name="AC Input Voltage Range",
        icon="mdi:transmission-tower",
        options=["Appliance", "UPS"],
        options_map={
            "Appliance": 0,
            "UPS": 1,
        },
    ),
    FelicitySelectDescription(
        key="outputMode",
        name="Output Mode",
        icon="mdi:power-plug",
        options=[
            "Single",
            "Single Phase Parallel",
            "Three Phase Parallel R",
            "Three Phase Parallel S",
            "Three Phase Parallel T",
            "Two Phase Parallel A",
            "Two Phase Parallel B",
        ],
        options_map={
            "Single": 0,
            "Single Phase Parallel": 1,
            "Three Phase Parallel R": 2,
            "Three Phase Parallel S": 3,
            "Three Phase Parallel T": 4,
            "Two Phase Parallel A": 5,
            "Two Phase Parallel B": 6,
        },
    ),
    FelicitySelectDescription(
        key="outputVoltage",
        name="Output Voltage",
        icon="mdi:flash",
        options=["220 V", "230 V", "240 V"],
        options_map={
            "220 V": 220,
            "230 V": 230,
            "240 V": 240,
        },
    ),
    FelicitySelectDescription(
        key="frequency",
        name="Output Frequency",
        icon="mdi:sine-wave",
        options=["50 Hz", "60 Hz"],
        options_map={
            "50 Hz": 0,
            "60 Hz": 1,
        },
    ),
)


def _parse_enum_options_from_range(rang: str | None) -> dict[str, int] | None:
    """Parse OpenAPI enum range strings like '0:Utility First 1:Solar First' into {label: int}."""
    if not rang or ":" not in str(rang):
        return None
    import re

    text = str(rang).strip()
    matches = list(re.finditer(r"(\d+)\s*:\s*", text))
    if not matches:
        return None
    result: dict[str, int] = {}
    for idx, match in enumerate(matches):
        code = int(match.group(1))
        val_start = match.end()
        val_end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        label = text[val_start:val_end].strip()
        if label:
            result[label] = code
    return result or None


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities):
    """Set up the select platform dynamically based on discovered devices."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    if not getattr(coordinator, "enable_remote_controls", True):
        _LOGGER.info("Remote controls disabled in integration options; skipping select entities")
        return

    entities = []
    if coordinator.data:
        for device_sn, device_info in coordinator.data.items():
            device_type = device_info.get("type")
            settings = device_info.get("settings", {})
            if device_type != DeviceTypeEnum.LITHIUM_BATTERY_PACK:
                if not settings or coordinator.api.has_openapi_permissions is False:
                    _LOGGER.info(
                        "Skipping select entities for inverter %s: remote control not permitted or settings unavailable",
                        device_sn,
                    )
                    continue
                param_specs = {
                    p.get("fieldName"): p
                    for p in device_info.get("settingParams", [])
                    if isinstance(p, dict) and p.get("fieldName")
                }
                created = 0
                for desc in SELECT_DESCRIPTIONS:
                    if desc.key not in settings and desc.key not in param_specs:
                        continue
                    entities.append(
                        FelicityInverterSelect(
                            coordinator,
                            device_sn,
                            desc,
                            param_spec=param_specs.get(desc.key),
                        )
                    )
                    created += 1
                _LOGGER.info(
                    "Created %d select entities for inverter %s",
                    created,
                    device_sn,
                )

    if entities:
        _LOGGER.info("Adding %d select entity/entities to Home Assistant", len(entities))
        async_add_entities(entities)


class FelicityInverterSelect(CoordinatorEntity, SelectEntity):
    """Select entity for controlling inverter operating modes and choices."""

    entity_description: FelicitySelectDescription

    def __init__(
        self,
        coordinator,
        device_sn: str,
        description: FelicitySelectDescription,
        param_spec: dict | None = None,
    ):
        super().__init__(coordinator)
        self.entity_description = description
        self.device_sn = device_sn
        self._attr_unique_id = f"{device_sn}_{description.key}"

        dynamic_map = _parse_enum_options_from_range(
            param_spec.get("rang") if isinstance(param_spec, dict) else None
        )
        if dynamic_map:
            self._options_map = dynamic_map
            self._attr_options = list(dynamic_map.keys())
        else:
            self._options_map = dict(description.options_map)
            self._attr_options = list(description.options)
        self._int_to_mode = {v: k for k, v in self._options_map.items()}

        device_entry = coordinator.data.get(device_sn, {}) if coordinator and coordinator.data else {}
        model_name = device_entry.get("modelName") or "Solar Inverter"
        firmware_version = device_entry.get("firmwareVersion")
        device_name = device_entry.get("alias") or f"Felicity Inverter {device_sn}"

        device_info = {
            "identifiers": {("felicity_solar", device_sn)},
            "name": device_name,
            "manufacturer": "Felicity Solar",
            "model": model_name,
        }
        if firmware_version:
            device_info["sw_version"] = str(firmware_version)

        self._attr_device_info = device_info

    @property
    def current_option(self) -> str | None:
        """Return the current selected option."""
        device_entry = self.coordinator.data.get(self.device_sn, {})
        settings = device_entry.get("settings", {})
        raw_val = settings.get(self.entity_description.key)

        if raw_val is None:
            # For operatedMode, fall back to telemetry workMode if settings not yet populated
            if self.entity_description.key == "operatedMode":
                telemetry_mode = device_entry.get("data", {}).get("workMode")
                for opt in self._attr_options:
                    if opt.lower() in str(telemetry_mode).lower():
                        return opt
            return None

        try:
            return self._int_to_mode.get(int(raw_val))
        except (ValueError, TypeError):
            return None

    async def async_select_option(self, option: str) -> None:
        """Apply option change to inverter."""
        if option not in self._options_map:
            _LOGGER.error("Invalid option '%s' for %s", option, self.entity_description.key)
            return

        target_int = self._options_map[option]
        key = self.entity_description.key
        _LOGGER.info("Setting %s to '%s' (%d) for device %s", key, option, target_int, self.device_sn)

        success = await self.coordinator.api.set_device_setting(self.device_sn, {key: target_int})
        if success:
            device_entry = self.coordinator.data.get(self.device_sn)
            if device_entry and "settings" in device_entry:
                device_entry["settings"][key] = target_int
            self.async_write_ha_state()
            await self.coordinator.async_request_refresh()
        else:
            _LOGGER.error("Failed to set %s to '%s' on device %s", key, option, self.device_sn)
