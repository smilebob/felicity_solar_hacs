# felicity_solar

## Overview
Home Assistant custom integration (`cloud_polling`, domain `felicity_solar`, version `1.1.7`) communicating with the Felicity Solar / Shine cloud backend and OpenAPI (`shine.felicitysolar.com` for login RSA key scraping, plus the configured regional API node: `shine-api.felicitysolar.com` with `Node: INT`, `shine-api-eu.felicitysolar.com` with `Node: EU`, or a custom `https://` URL). It authenticates via email/password (RSA-encrypted login + JWT bearer/refresh tokens persisted locally), polls discovered inverters and lithium battery packs on a configurable interval, exposes read-only sensor entities and writable control entities (numbers, selects, switches) when OpenAPI permissions are available, and registers Home Assistant services for settings, eco rules, energy queries, and history queries.

## Interface
- **Manifest & Constants**
  - `[manifest.json:domain]` Integration domain `"felicity_solar"`, name `"Felicity Solar (Smilebob Edition)"`, version `"1.1.7"`, `iot_class` `"cloud_polling"`, `config_flow: true`, `dependencies: []`, `requirements: ["pycryptodome>=3.18.0", "PyJWT>=2.8.0"]`.
  - `[const.py:DOMAIN]` `"felicity_solar"`, `[const.py:CONF_EMAIL]` `"email"`, `[const.py:CONF_PASSWORD]` `"password"`, `[const.py:CONF_UPDATE_INTERVAL]` `"update_interval"`, `[const.py:DEFAULT_UPDATE_INTERVAL]` `120`, `[const.py:CONF_SERVER]` `"server"`, `[const.py:CONF_CUSTOM_SERVER_URL]` `"custom_server_url"`, `[const.py:SERVER_URLS]` (`international`: `https://shine-api.felicitysolar.com`, `europe`: `https://shine-api-eu.felicitysolar.com`), `[const.py:SERVER_NODE_CODES]` (`international`: `"INT"`, `europe`: `"EU"`), `[const.py:resolve_server_url]`, `[const.py:resolve_entry_server_url]`, `[const.py:resolve_node_code]`, `[const.py:resolve_entry_node_code]`.
- **Integration Entry Point & HA Services**
  - `[__init__.py:PLATFORMS]` `[Platform.SENSOR, Platform.SELECT, Platform.NUMBER, Platform.SWITCH]`.
  - `[__init__.py:async_setup_entry]` `(hass: HomeAssistant, entry: ConfigEntry) -> bool`: creates `FelicitySolarCoordinator`, runs first refresh, stores it in `hass.data[DOMAIN][entry.entry_id]`, forwards setup to `PLATFORMS`, registers options update listener and HA services.
  - `[__init__.py:async_update_options]` `(hass: HomeAssistant, entry: ConfigEntry) -> None`: reloads the config entry when the coordinator is absent or `base_url` changed (skipping duplicate reload during reauth), otherwise updates `coordinator.update_interval` and triggers refresh.
  - `[__init__.py:async_unload_entry]` `(hass: HomeAssistant, entry: ConfigEntry) -> bool`: closes `coordinator._session`, unloads `PLATFORMS`, cleans up `hass.data[DOMAIN]` and services when last entry is removed.
  - `[__init__.py:_get_coordinator_for_device]` `(hass: HomeAssistant, device_sn: str) -> FelicitySolarCoordinator | None`.
  - `[__init__.py:SERVICE_SET_SETTING]` / `[services.yaml:set_device_setting]` (`device_sn`, `params`).
  - `[__init__.py:SERVICE_SET_ECO_RULE]` / `[services.yaml:set_eco_rule]` (`device_sn`, `rule_index` 1..6, `rule_mode` `"0"`..`"3"`, `start_time`, `stop_time`, optional `power`, `soc`, `voltage`, `start_day`, `stop_day`, `days_of_effective_week`).
  - `[__init__.py:SERVICE_QUERY_ENERGY]` / `[services.yaml:query_energy_data]` (`device_sn`, `time_dimension` day/month/year/total, optional `date_str`).
  - `[__init__.py:SERVICE_QUERY_HISTORY]` / `[services.yaml:query_history_data]` (`device_sn`, optional `date_str`).
- **Config & Options Flow**
  - `[config_flow.py:DATA_SCHEMA]` Voluptuous schema requiring `CONF_EMAIL`, `CONF_PASSWORD`, `CONF_SERVER` (`international`/`europe`), and optional `CONF_CUSTOM_SERVER_URL`.
  - `[config_flow.py:FelicitySolarConfigFlow]` (`VERSION = 1`): `async_get_options_flow`, `async_step_user`, `async_step_reauth`, `async_step_reauth_confirm` (all exposing server region + optional custom HTTPS URL).
  - `[config_flow.py:FelicitySolarOptionsFlowHandler]` `async_step_init` with `CONF_UPDATE_INTERVAL` (`min=10`, `max=600`, `step=5`, unit `"s"`, `mode=BOX`), `CONF_SERVER`, and optional `CONF_CUSTOM_SERVER_URL`.
  - `[strings.json:config]` / `[strings.json:options]` / `[strings.json:selector]` UI labels, selector options (`international`, `europe`), and error/abort messages (`invalid_auth`, `wrong_server`, `invalid_server_url`, `cannot_connect`, `unknown`).
- **Cloud API Client**
  - `[api.py:create_felicity_client_session]` `(hass=None) -> aiohttp.ClientSession` using `aiohttp.TCPConnector(ssl=False)`.
  - `[api.py:FelicityAuthError]` `ValueError` subclass raised on login credential rejection (`1002006`) or inactive account (`1002001`); `[api.py:FelicityServerRegionError]` `FelicityAuthError` subclass raised on regional server mismatch (`1006062`).
  - `[api.py:DEFAULT_RSA_PUBLIC_KEY]` Fallback RSA public key used if scraping `LOGIN_URL` fails.
  - `[api.py:DeviceTypeEnum]` `str` Enum: `LITHIUM_BATTERY_PACK`, `HIGH_FREQUENCY_INVERTER`, `LOW_FREQUENCY_INVERTER`, `HYBRID_INVERTER`, `ENERGY_STORAGE_INVERTER`, `TREX_INVERTER`, `SINGLE_PHASE_HYBRID_INVERTER`.
  - `[api.py:FelicitySolarAPI]` Constants: `JSON_FILE_PATH = "data/felicitySolarToken.json"`, `LOGIN_URL`, `API_URL_DEVICE_LIST`, `API_URL_DEVICE_SNAPSHOT`, `API_URL_USER_LOGIN`, `API_URL_REFRESH_TOKEN`, `API_URL_DEVICE_BASIC`, `API_URL_DEVICE_WARN`, `API_URL_DEVICE_SETTING`, `API_URL_DEVICE_SETTING_QUERY`, `API_URL_DEVICE_ENERGY`, `API_URL_DEVICE_HISTORY`.
  - `[api.py:FelicitySolarAPI.initialize]`, `[api.py:FelicitySolarAPI.refresh_devices]`, `[api.py:FelicitySolarAPI.get_devices_serial_numbers]`.
  - `[api.py:FelicitySolarAPI.get_device_basic_info]` (`GET {API_URL_DEVICE_BASIC}{device_sn}`).
  - `[api.py:FelicitySolarAPI.get_device_warnings]` (`GET {API_URL_DEVICE_WARN}{device_sn}`).
  - `[api.py:FelicitySolarAPI.get_device_settings]` (`GET {API_URL_DEVICE_SETTING_QUERY}{device_sn}?deviceSn={device_sn}`, HTTP 404 fallback `GET {API_URL_DEVICE_SETTING}?deviceSn={device_sn}`).
  - `[api.py:FelicitySolarAPI.set_device_setting]` (`POST {API_URL_DEVICE_SETTING}` with `{"deviceSn": device_sn, "content": content}`).
  - `[api.py:FelicitySolarAPI.get_device_energy_data]` (`GET {API_URL_DEVICE_ENERGY}`).
  - `[api.py:FelicitySolarAPI.get_device_history_data]` (`GET {API_URL_DEVICE_HISTORY}{device_sn}`).
  - `[api.py:FelicitySolarAPI.get_device_snapshot]` (`POST {API_URL_DEVICE_SNAPSHOT}`).
- **Data Coordinator**
  - `[coordinator.py:WORK_MODE_MAP]` Maps codes `0..8` (`Power On`, `Standby`, `Bypass`, `Off-Grid`, `Fault`, `Line Mode`, `PV Charge`, `Gen Mode`, `Turn Off`).
  - `[coordinator.py:_safe_float]`, `[coordinator.py:_safe_int]`, `[coordinator.py:_parse_cell_voltage]`, `[coordinator.py:_extract_voltage_list]`, `[coordinator.py:_get_cell_raw_value]`, `[coordinator.py:_calculate_battery_remaining_energy]`.
  - `[coordinator.py:FelicitySolarCoordinator]` `DataUpdateCoordinator` subclass polling all discovered devices via `_async_update_data` into `{device_sn: {"type", "serialNumber", "firmwareVersion", "collectorSn", "data", ...}}` (with `"settings"`, `"productTypeEnum"`, `"modelName"` for inverters).
- **Sensor Platforms**
  - `[sensor.py:async_setup_entry]` Dispatches `create_inverter_sensors` or `create_battery_sensors` per device type.
  - `[sensors_battery.py:BATTERY_DESCRIPTIONS]` 50 `SensorEntityDescription` items; `[sensors_battery.py:create_battery_sensors]`; `[sensors_battery.py:FelicityBatterySensor]`.
  - `[sensors_inverter.py:INVERTER_DESCRIPTIONS]` 107 `SensorEntityDescription` items; `[sensors_inverter.py:create_inverter_sensors]`; `[sensors_inverter.py:FelicityInverterSensor]`.
- **Control Platforms (Inverter Settings)**
  - `[number.py:FelicityNumberDescription]`, `[number.py:NUMBER_DESCRIPTIONS]` (11 items), `[number.py:async_setup_entry]`, `[number.py:FelicityInverterNumber]`.
  - `[select.py:FelicitySelectDescription]`, `[select.py:SELECT_DESCRIPTIONS]` (5 items), `[select.py:async_setup_entry]`, `[select.py:FelicityInverterSelect]`.
  - `[switch.py:SWITCH_DESCRIPTIONS]` (10 items), `[switch.py:async_setup_entry]`, `[switch.py:FelicityInverterSwitch]`.

## Invariants
- `[__init__.py:async_setup_entry]` `update_interval` prefers `entry.options[CONF_UPDATE_INTERVAL]` over `entry.data[CONF_UPDATE_INTERVAL]`, defaulting to `DEFAULT_UPDATE_INTERVAL` (`120`). `base_url` is resolved via `[const.py:resolve_entry_server_url]` using key presence in `entry.options` before `entry.data`. First refresh runs before storing coordinator and forwarding platform setup.
- `[__init__.py:async_update_options]` Reloads the config entry via `async_reload` if the coordinator is absent or `coordinator.api.base_url` differs from the newly resolved URL; otherwise updates `update_interval` in place and refreshes.
- `[__init__.py:async_setup_entry]` / `[__init__.py:async_unload_entry]` All 4 HA services are registered with `SupportsResponse.OPTIONAL` only if missing, and removed only when `hass.data[DOMAIN]` becomes empty.
- `[__init__.py:_get_coordinator_for_device]` Falls back to the first `FelicitySolarCoordinator` in `hass.data[DOMAIN]` if `device_sn` does not match any coordinator's data or serial list.
- `[__init__.py:async_handle_set_eco_rule]` Maps snake_case rule fields to camelCase under `ecoRule{rule_index}` and casts `rule_mode` to `int` (falling back to raw value on `ValueError`/`TypeError`).
- `[config_flow.py:_validate_credentials]` Maps `FelicityServerRegionError` -> `wrong_server`, `FelicityAuthError` -> `invalid_auth`, `(aiohttp.ClientError, TimeoutError)` -> `cannot_connect`, and other errors -> `unknown`; closes the temporary `aiohttp.ClientSession` in `finally`. Options flow runs credential validation only when the resolved `base_url` changed; `async_step_reauth_confirm` syncs server fields in `entry.options` if present alongside `entry.data`.
- `[config_flow.py:FelicitySolarOptionsFlowHandler.async_step_init]` Bounds `update_interval` to `10..600` seconds (step `5`).
- `[const.py:resolve_server_url]` Requires `https://` scheme and non-empty hostname for non-blank `custom_server_url` and strips trailing `/`.
- `[api.py:create_felicity_client_session]` Disables TLS certificate verification globally via `aiohttp.TCPConnector(ssl=False)`.
- `[api.py:FelicitySolarAPI]` Configures no explicit HTTP timeout on `aiohttp.ClientSession` or requests; has no asyncio/threading locks around token state or `JSON_FILE_PATH` I/O.
- `[api.py:FelicitySolarAPI._is_logged_in]` Requires non-empty `bearer_token` and `token_expiration > datetime.now()`.
- `[api.py:FelicitySolarAPI._login]` / `[api.py:FelicitySolarAPI._refresh_token]` Decodes JWTs (after stripping `"Bearer_"`) with `verify_signature=False`; `_login` encrypts password using RSA `PKCS1_v1_5` with a public key scraped from `LOGIN_URL` JS bundles (`[api.py:FelicitySolarAPI._extract_public_key]`, falling back to `[api.py:DEFAULT_RSA_PUBLIC_KEY]` on scrape failure) and raises `[api.py:FelicityAuthError]` on codes `1002006`/`1002001` and `[api.py:FelicityServerRegionError]` on `1006062` (re-raised past OpenAPI `except Exception` handlers).
- `[api.py:FelicitySolarAPI._load_from_file]` / `[api.py:FelicitySolarAPI._save_to_file]` Keys cached tokens by `(email, base_url)` (legacy entries without `"baseUrl"` match only `SERVER_URLS[DEFAULT_SERVER]`) to prevent cross-node JWT reuse.
- `[api.py:FelicitySolarAPI._handle_permission_denied]` Code `2001528` sets `has_openapi_permissions = False`, short-circuiting subsequent OpenAPI read/write calls (including `set_device_setting`) without network I/O.
- `[api.py:FelicitySolarAPI]` `get_device_basic_info`, `get_device_warnings`, `get_device_settings` (primary path), `set_device_setting`, `get_device_energy_data`, `get_device_history_data`, and `get_device_snapshot` recursively retry after `_login()` on response code `(999, 998)` with no retry cap or backoff.
- `[api.py:FelicitySolarAPI._load_devices_serial_numbers]` Fetches only `pageNum=1, pageSize=10` without pagination.
- `[coordinator.py:_parse_cell_voltage]` Values `< 100` are converted from V to mV (`* 1000.0`); values `>= 100` remain mV; values `<= 0` return `None`.
- `[coordinator.py:_calculate_battery_remaining_energy]` Direct energy values `> 100` are converted from Wh to kWh (`/ 1000.0`); positive values only (`soc >= 0`).
- `[coordinator.py:FelicitySolarCoordinator._async_update_data]` Battery `ratedEnergy > 100` and inverter `ratedPower > 100` are divided by `1000.0` (with inverter regex fallback `r'(\d+)\s*K'` on `model_display.upper()`). Per-device `FelicityAuthError` propagates to raise `ConfigEntryAuthFailed` (triggering HA reauth); other per-device exceptions are caught and skipped; other top-level exceptions raise `UpdateFailed`.
- `[coordinator.py:FelicitySolarCoordinator._async_update_data]` Preserves cached inverter `settings` if a subsequent `get_device_settings` returns empty.
- `[coordinator.py:FelicitySolarCoordinator._async_update_data]` Battery warning message uses key `'warnMsg'`, matching `[sensors_battery.py:BATTERY_DESCRIPTIONS]`; inverter keys `'acGridFrequencyL2'` and `'acGridFrequencyL3'` are exposed in `[sensors_inverter.py:INVERTER_DESCRIPTIONS]` with `entity_registry_enabled_default=False`.
- `[sensors_battery.py:FelicityBatterySensor.available]` Entities whose key starts with `'cellVolt'` return `False` when their value is `None`; other battery and inverter sensors use default `CoordinatorEntity.available`.
- `[number.py:async_setup_entry]` / `[select.py:async_setup_entry]` / `[switch.py:async_setup_entry]` Create control entities only for `DeviceTypeEnum.HIGH_FREQUENCY_INVERTER` when `settings` is non-empty and `coordinator.api.has_openapi_permissions is not False`.
- `[number.py:FelicityInverterNumber.async_set_native_value]` Rounds to 1 decimal when `step < 1.0`, else to `int`.
- `[select.py:FelicityInverterSelect.current_option]` Falls back to telemetry `data['workMode']` substring match when `operatedMode` setting is `None`; `[select.py:FelicityInverterSelect.async_select_option]` rejects unknown options without calling the API; `zeroExportFunction` maps `'To Load': 1` and `'To CT': 2` (no `0`).
- `[switch.py:FelicityInverterSwitch.is_on]` Evaluates `int(val) == 1`; returns `None` on `None`, `''`, `ValueError`, or `TypeError`.

## Side Effects
- `[__init__.py:async_setup_entry]` / `[__init__.py:async_unload_entry]` Mutates `hass.data[DOMAIN]`, registers/removes up to 4 Home Assistant services, forwards/unloads `PLATFORMS`, and closes `coordinator._session` on unload.
- `[__init__.py:async_update_options]` Reloads the config entry via `hass.config_entries.async_reload` when the coordinator is absent or `base_url` changed, otherwise mutates `coordinator.update_interval` and requests coordinator refresh.
- `[config_flow.py:_validate_credentials]` Opens and closes (`finally`) a temporary `aiohttp.ClientSession` to verify credentials against the target `base_url`; `async_step_reauth_confirm` updates config entry data/options and reloads the entry.
- `[api.py:FelicitySolarAPI._read_token_file_sync]` / `[api.py:FelicitySolarAPI._write_token_file_sync]` Reads/creates/writes plaintext JSON credentials (`email`, `baseUrl`, `bearer`, `refreshToken`, `exp`) at relative path `"data/felicitySolarToken.json"` via `asyncio.to_thread`.
- `[api.py:FelicitySolarAPI]` Performs HTTPS GET/POST calls with the `Node` header (`INT` or `EU`) to `shine.felicitysolar.com` (scraping JS bundles for RSA key, with static fallback) and the configured `base_url` (`shine-api.felicitysolar.com`, `shine-api-eu.felicitysolar.com`, or custom `https://` URL) for login, refresh, device listing, snapshots, basic info, warnings, settings read/write, energy, and history, mutating token attributes and `has_openapi_permissions`.
- `[coordinator.py:FelicitySolarCoordinator._async_update_data]` Performs periodic cloud API polling per device, mutates in-memory `self._unsupported_cells_logged`, and logs telemetry/errors via `_LOGGER`.
- `[sensor.py:async_setup_entry]` / `[number.py:async_setup_entry]` / `[select.py:async_setup_entry]` / `[switch.py:async_setup_entry]` Register entities in Home Assistant via `async_add_entities`.
- `[number.py:FelicityInverterNumber.async_set_native_value]` / `[select.py:FelicityInverterSelect.async_select_option]` / `[switch.py:FelicityInverterSwitch.async_turn_on]` / `[switch.py:FelicityInverterSwitch.async_turn_off]` Send remote write commands via `api.set_device_setting`; on truthy response mutate `coordinator.data[device_sn]['settings'][key]` in place, call `self.async_write_ha_state()`, and trigger `coordinator.async_request_refresh()`.

## Verification
- Run: `python3 -m unittest discover -s tests -v`
- Syntax check: `python3 -m py_compile custom_components/felicity_solar/*.py`
