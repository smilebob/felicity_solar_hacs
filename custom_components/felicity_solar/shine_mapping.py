"""Bidirectional mapping between Shine portal short field names and OpenAPI camelCase keys."""

from __future__ import annotations

import re
from typing import Any

# Maps OpenAPI camelCase setting keys to:
# - normalized English parameter names (from flsOpenApi.md / Shine product config)
# - known Shine short fieldName aliases (lowercase)
OPENAPI_TO_SHINE_HINTS: dict[str, tuple[str, ...]] = {
    # Selects (T-REX / IVGM)
    "operatedMode": ("workmode", "operatedmode", "operatingmode", "operm", "opermo"),
    "energyPriority": ("energypriority", "loadpriority", "powerpriority", "enprio"),
    "zeroExportFunction": ("zeroexportfunction", "zeroexportmode", "zeroexport", "antireflux", "zeroexp"),
    "acOutputRatedFrequency": ("acoutputratedfrequency", "acoutputfrequency", "outputratedfrequency", "aorfre"),
    "batteryModel": ("batterymodel", "batterymodeltype", "batterytype", "batty", "batmod"),
    # Selects (IVEM / IVPM / etc.)
    "outputPriority": ("outputpriority", "outputsourcepriority", "outprio"),
    "chargingPriority": ("chargingpriority", "chargersourcepriority", "chargepriority", "chgprio"),
    "mainsInputMode": ("mainsinputmode", "acinputvoltagerange", "acinputmode"),
    "outputMode": ("outputmode", "acoutputmode"),
    "outputVoltage": ("outputvoltage", "acoutputratedvoltage", "aorvol"),
    "frequency": ("outputfrequency", "ratedfrequency", "frequency"),
    # Numbers (T-REX / IVGM)
    "batteryMaxChargedCurrent": ("batterymaxchargecurrent", "batterymaxchargedcurrent", "maxchargecurrent", "bcchi"),
    "batteryMaxDischargeCurrent": ("batterymaxdischargecurrent", "maxdischargecurrent", "bcdhi", "bdchi"),
    "batteryOnGridDischargeDepthSoc": ("batteryongriddischargedepthsoc", "ongriddischargedepthsoc", "ongriddod"),
    "batteryOffGridDischargeDepthSoc": ("batteryoffgriddischargedepthsoc", "offgriddischargedepthsoc", "offgriddod"),
    "batteryChargedVoltage": ("batterychargedvoltage", "batterybulkchargevoltage", "bulkchargingvoltage", "bchgv"),
    "batteryFloatingChargedVoltage": ("batteryfloatingchargedvoltage", "batteryfloatvoltage", "floatingchargingvoltage", "bcvfg"),
    "gridChargeCurrent": ("gridchargecurrent", "gridchargecurrentlimit", "maxgridchargecurrent", "bccha"),
    "genChargeCurrent": ("genchargecurrent", "generatorchargecurrent", "generatorchargecurrentlimit"),
    "genAutoStartChargeSoc": ("genautostartchargesoc", "generatorautostartsoc", "genstartsoc"),
    "genAutoExitChargeSoc": ("genautoexitchargesoc", "generatorautoexitsoc", "genexitsoc"),
    "zeroExportAdjustmentPower": ("zeroexportadjustmentpower", "zeroexportpower", "feedinpower"),
    # Numbers (IVEM / IVPM / etc.)
    "maxChargedCurrent": ("maxchargedcurrent", "maxchargecurrent"),
    "maxGridChargedCurrent": ("maxgridchargedcurrent", "maxgridchargecurrent"),
    "batChargedVoltage": ("batchargedvoltage", "batterybulkchargevoltage"),
    "batFloatVoltage": ("batfloatvoltage", "batteryfloatvoltage"),
    "batCutOffVoltage": ("batcutoffvoltage", "batterycutoffvoltage", "lowdcvoltagecutoff", "bcoffv"),
    "dischargeCutOffSOC": ("dischargecutoffsoc", "batterycutoffsoc"),
    "lowSOCBatToChargeConversion": ("lowsocbattochargeconversion", "lowsocbacktogridcharge"),
    "batHighSOCtoDischarge": ("bathighsoctodischarge", "highsocbacktodischarge"),
    # Switches (T-REX / IVGM)
    "gridChargeEnable": ("gridchargeenable", "gridcharge", "acchargeenable", "gchen"),
    "buzzerEnable": ("buzzerenable", "buzzer", "alarmcontrol", "buzen"),
    "lcdBacklightEnable": ("lcdbacklightenable", "lcdbacklight", "backlightcontrol", "lcden"),
    "remoteOnOffEnable": ("remoteonoffenable", "inverterremotestandby", "remoteonoff", "remotestandby"),
    "remoteOutputOnOffControl": ("remoteoutputonoffcontrol", "acoutputrelay", "outputrelay"),
    "antiIslandingDetectionEnable": ("antiislandingdetectionenable", "antiislandingprotection", "antiislanding"),
    "gridPeakShavingEnable": ("gridpeakshavingenable", "gridpeakshaving", "peakshaving"),
    "timeOfUseEnable": ("timeofuseenable", "timeofuse", "touenable", "touen"),
    "genChargeEnable": ("genchargeenable", "generatorcharge", "generatorchargeenable"),
    "overLoadProtectionResetEnable": ("overloadprotectionresetenable", "overloadautoreset", "overloadrestart"),
    # Switches (IVEM / IVPM / etc.)
    "overloadToBypass": ("overloadtobypass", "overloadbypass"),
    "overTempRestart": ("overtemprestart", "overtemperatureautorestart"),
    "energyGenerationStorage": ("energygenerationstorage",),
}


# Keys whose values are in Volts (typically 40..60V) and may be sent in 0.1V fixed-point by Shine
VOLTAGE_SCALE_KEYS: frozenset[str] = frozenset(
    {
        "batteryChargedVoltage",
        "batteryFloatingChargedVoltage",
        "batChargedVoltage",
        "batFloatVoltage",
        "batCutOffVoltage",
    }
)


def _normalize_label(text: Any) -> str:
    """Normalize a parameter label or key to lowercase ASCII alphanumerics."""
    if not text:
        return ""
    return re.sub(r"[^a-z0-9]+", "", str(text).lower())


def _extract_shine_label(meta: dict[str, Any]) -> str:
    """Extract the best English label from a decoded Shine setting metadata entry."""
    for key in ("parameterName", "paramName", "name", "label", "enName", "fieldEnName"):
        val = meta.get(key)
        if val and isinstance(val, str) and val.strip():
            return val.strip()
    return ""


def _format_shine_enum_range(enum_list: Any) -> str | None:
    """Convert a Shine enumList into OpenAPI '0:Label 1:Label' range string."""
    if not isinstance(enum_list, list) or not enum_list:
        return None
    parts: list[str] = []
    for item in enum_list:
        if not isinstance(item, dict):
            continue
        val = item.get("value") if item.get("value") is not None else item.get("code")
        label = item.get("label") or item.get("name") or item.get("text")
        if val is not None and label:
            parts.append(f"{val}:{str(label).strip()}")
    return " ".join(parts) if parts else None


def build_shine_key_map(
    raw_settings: dict[str, Any],
    shine_config: dict[str, dict[str, Any]] | None = None,
) -> tuple[dict[str, str], list[dict[str, Any]]]:
    """Map OpenAPI camelCase keys to Shine short field names and synthesize OpenAPI settingParams.

    Returns:
        (openapi_to_shine, setting_params)
    """
    config = shine_config or {}
    openapi_to_shine: dict[str, str] = {}
    setting_params: list[dict[str, Any]] = []

    # Precompute lookup indices from raw_settings keys and shine_config labels
    raw_by_norm: dict[str, str] = {_normalize_label(k): k for k in raw_settings}
    label_to_shine: dict[str, str] = {}
    for short_key, meta in config.items():
        if not isinstance(meta, dict):
            continue
        norm_label = _normalize_label(_extract_shine_label(meta))
        if norm_label and norm_label not in label_to_shine:
            label_to_shine[norm_label] = short_key

    used_shine_keys: set[str] = set()
    for openapi_key, hints in OPENAPI_TO_SHINE_HINTS.items():
        matched_shine: str | None = None
        # 1. Exact OpenAPI key already present in raw_settings
        if openapi_key in raw_settings:
            matched_shine = openapi_key
        else:
            # 2. Match via Shine config English label
            for hint in hints:
                candidate = label_to_shine.get(hint)
                if candidate and candidate in raw_settings and candidate not in used_shine_keys:
                    matched_shine = candidate
                    break
            # 3. Fallback: match via known short key name directly in raw_settings
            if matched_shine is None:
                for hint in hints:
                    candidate = raw_by_norm.get(hint)
                    if candidate and candidate not in used_shine_keys:
                        matched_shine = candidate
                        break

        if matched_shine is None:
            continue
        raw_val = raw_settings.get(matched_shine)
        if raw_val is None or raw_val == "":
            continue

        openapi_to_shine[openapi_key] = matched_shine
        used_shine_keys.add(matched_shine)

        meta = config.get(matched_shine)
        if isinstance(meta, dict):
            rang = _format_shine_enum_range(meta.get("enumList"))
            if not rang:
                min_v = meta.get("min") if meta.get("min") is not None else meta.get("minVal")
                max_v = meta.get("max") if meta.get("max") is not None else meta.get("maxVal")
                if min_v is not None and max_v is not None:
                    rang = f"{min_v}~{max_v}"
            param_entry: dict[str, Any] = {"fieldName": openapi_key}
            if rang:
                param_entry["rang"] = rang
            if meta.get("unit"):
                param_entry["unit"] = meta["unit"]
            setting_params.append(param_entry)

    return openapi_to_shine, setting_params


def enrich_shine_settings(
    raw_settings: dict[str, Any],
    openapi_to_shine: dict[str, str],
) -> tuple[dict[str, Any], dict[str, float]]:
    """Return (enriched_settings, shine_scales) with fixed-point voltage values normalized to Volts.

    Shine's `get_command_setting_original_value` often returns battery voltages in 0.1V units
    (e.g. `556` for `55.6 V`, `480` for `48.0 V`). When a voltage key's numeric value exceeds
    100, we divide by 10.0 on read and record `scale = 10.0` so writes multiply back to raw units.
    """
    enriched = dict(raw_settings)
    scales: dict[str, float] = {}
    for openapi_key, shine_key in openapi_to_shine.items():
        if openapi_key not in enriched and shine_key in raw_settings:
            val = raw_settings[shine_key]
            if openapi_key in VOLTAGE_SCALE_KEYS and val not in (None, ""):
                try:
                    num = float(val)
                    if num > 100.0:
                        val = round(num / 10.0, 1)
                        scales[openapi_key] = 10.0
                except (ValueError, TypeError):
                    pass
            enriched[openapi_key] = val
    return enriched, scales
