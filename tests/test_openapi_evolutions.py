import asyncio
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _ensure_ha_mocks() -> None:
    """Install minimal Home Assistant mocks for unit testing outside HA."""
    if "homeassistant.exceptions" not in sys.modules:
        ha_exceptions = types.ModuleType("homeassistant.exceptions")

        class ConfigEntryAuthFailed(Exception):
            pass

        ha_exceptions.ConfigEntryAuthFailed = ConfigEntryAuthFailed
        sys.modules["homeassistant.exceptions"] = ha_exceptions

    if "homeassistant.core" not in sys.modules:
        ha = types.ModuleType("homeassistant")
        ha_core = types.ModuleType("homeassistant.core")
        ha_core.HomeAssistant = MagicMock
        ha_core.ServiceCall = MagicMock
        ha_core.SupportsResponse = MagicMock
        ha_config = types.ModuleType("homeassistant.config_entries")
        ha_config.ConfigEntry = MagicMock
        ha_const = types.ModuleType("homeassistant.const")
        ha_const.PERCENTAGE = "%"

        class Platform:
            SENSOR = "sensor"
            SELECT = "select"
            NUMBER = "number"
            SWITCH = "switch"

        ha_const.Platform = Platform
        ha_const.UnitOfElectricPotential = MagicMock(VOLT="V", MILLIVOLT="mV")
        ha_const.UnitOfElectricCurrent = MagicMock(AMPERE="A")
        ha_const.UnitOfPower = MagicMock(WATT="W", KILO_WATT="kW")
        ha_const.UnitOfEnergy = MagicMock(KILO_WATT_HOUR="kWh")
        ha_const.UnitOfTemperature = MagicMock(CELSIUS="°C")
        ha_const.UnitOfFrequency = MagicMock(HERTZ="Hz")
        ha_const.UnitOfApparentPower = MagicMock(VOLT_AMPERE="VA")

        ha_sensor = types.ModuleType("homeassistant.components.sensor")
        ha_sensor.SensorDeviceClass = MagicMock()
        ha_sensor.SensorStateClass = MagicMock()

        class SensorEntityDescription:
            def __init__(self, key, name=None, **kwargs):
                self.key = key
                self.name = name
                for k, v in kwargs.items():
                    setattr(self, k, v)

        class SensorEntity:
            entity_description = None
            _attr_device_info = {}
            _attr_unique_id = ""

        ha_sensor.SensorEntityDescription = SensorEntityDescription
        ha_sensor.SensorEntity = SensorEntity

        ha_coord = types.ModuleType("homeassistant.helpers.update_coordinator")

        class CoordinatorEntity:
            def __init__(self, coordinator):
                self.coordinator = coordinator

        class DataUpdateCoordinator:
            def __init__(self, *args, **kwargs):
                self.data = {}

        class UpdateFailed(Exception):
            pass

        ha_coord.CoordinatorEntity = CoordinatorEntity
        ha_coord.DataUpdateCoordinator = DataUpdateCoordinator
        ha_coord.UpdateFailed = UpdateFailed

        sys.modules["homeassistant"] = ha
        sys.modules["homeassistant.core"] = ha_core
        sys.modules["homeassistant.config_entries"] = ha_config
        sys.modules["homeassistant.const"] = ha_const
        sys.modules["homeassistant.components"] = MagicMock()
        sys.modules["homeassistant.components.sensor"] = ha_sensor
        sys.modules["homeassistant.helpers"] = MagicMock()
        sys.modules["homeassistant.helpers.update_coordinator"] = ha_coord
        sys.modules["jwt"] = MagicMock()
        sys.modules["Crypto"] = MagicMock()
        sys.modules["Crypto.PublicKey"] = MagicMock()
        sys.modules["Crypto.Cipher"] = MagicMock()
        sys.modules["aiohttp"] = MagicMock()

    # Ensure number, select, switch component mocks exist
    if "homeassistant.components.number" not in sys.modules:
        ha_number = types.ModuleType("homeassistant.components.number")
        from dataclasses import dataclass

        @dataclass(frozen=True, kw_only=True)
        class NumberEntityDescription:
            key: str
            name: str | None = None
            native_unit_of_measurement: str | None = None
            icon: str | None = None

        class NumberEntity:
            pass

        class NumberMode:
            BOX = "box"

        ha_number.NumberEntity = NumberEntity
        ha_number.NumberEntityDescription = NumberEntityDescription
        ha_number.NumberMode = NumberMode
        sys.modules["homeassistant.components.number"] = ha_number

    if "homeassistant.components.select" not in sys.modules:
        ha_select = types.ModuleType("homeassistant.components.select")
        from dataclasses import dataclass

        @dataclass(frozen=True, kw_only=True)
        class SelectEntityDescription:
            key: str
            name: str | None = None
            icon: str | None = None
            options: list[str] | None = None

        class SelectEntity:
            pass

        ha_select.SelectEntity = SelectEntity
        ha_select.SelectEntityDescription = SelectEntityDescription
        sys.modules["homeassistant.components.select"] = ha_select

    if "homeassistant.components.switch" not in sys.modules:
        ha_switch = types.ModuleType("homeassistant.components.switch")
        from dataclasses import dataclass

        @dataclass(frozen=True, kw_only=True)
        class SwitchEntityDescription:
            key: str
            name: str | None = None
            icon: str | None = None

        class SwitchEntity:
            pass

        ha_switch.SwitchEntity = SwitchEntity
        ha_switch.SwitchEntityDescription = SwitchEntityDescription
        sys.modules["homeassistant.components.switch"] = ha_switch


_ensure_ha_mocks()
from tests._ha_mocks import ensure_ha_helper_mocks

ensure_ha_helper_mocks()

from custom_components.felicity_solar import api as api_module
from custom_components.felicity_solar.api import DeviceTypeEnum, FelicitySolarAPI
from custom_components.felicity_solar.const import CONF_EMAIL, CONF_PASSWORD, CONF_SERVER, DOMAIN, SERVER_EUROPE
from custom_components.felicity_solar.coordinator import FelicitySolarCoordinator
from custom_components.felicity_solar.diagnostics import REDACTED, async_get_config_entry_diagnostics
from custom_components.felicity_solar import number as number_module
from custom_components.felicity_solar import select as select_module
from custom_components.felicity_solar import sensor as sensor_module
from custom_components.felicity_solar import switch as switch_module
from custom_components.felicity_solar.sensors_plant import PLANT_DESCRIPTIONS


class _AsyncResponseCM:
    def __init__(self, status: int, payload: dict):
        self.status = status
        self._payload = payload

    def raise_for_status(self) -> None:
        if self.status >= 400:
            raise RuntimeError(f"HTTP {self.status}")

    async def json(self) -> dict:
        return self._payload

    async def text(self) -> str:
        return str(self._payload)

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False


class TestPhase1ApiResilience(unittest.IsolatedAsyncioTestCase):
    def test_coordinator_uses_ha_shared_clientsession_with_tls(self):
        self.assertFalse(hasattr(api_module, "create_felicity_client_session"))
        shared_session = MagicMock(name="shared_tls_session")
        hass = MagicMock()
        with patch(
            "custom_components.felicity_solar.coordinator.async_get_clientsession",
            return_value=shared_session,
        ) as mock_get_session:
            coord = FelicitySolarCoordinator(
                hass=hass,
                email="user@example.com",
                password="secret",
                update_interval=120,
                entry_id="entry_tls",
            )
            mock_get_session.assert_called_once_with(hass)
            self.assertIs(coord.api.session, shared_session)
            self.assertFalse(hasattr(coord, "_session"))

    async def test_bounded_retry_prevents_infinite_recursion_on_999(self):
        session = MagicMock()
        session.get = MagicMock(side_effect=lambda *a, **kw: _AsyncResponseCM(200, {"code": 999, "message": "expired"}))
        session.post = MagicMock(side_effect=lambda *a, **kw: _AsyncResponseCM(200, {"code": 999, "message": "expired"}))

        client = FelicitySolarAPI("user@example.com", "secret", session)
        client._ensure_authenticated = AsyncMock()
        client._login = AsyncMock()
        client.bearer_token = "Bearer_tok"

        self.assertEqual(await client.get_device_basic_info("INV1"), {})
        self.assertEqual(session.get.call_count, 2)
        self.assertEqual(client._login.call_count, 1)

        session.get.reset_mock()
        client._login.reset_mock()
        self.assertEqual(await client.get_device_warnings("INV1"), [])
        self.assertEqual(session.get.call_count, 2)
        self.assertEqual(client._login.call_count, 1)

        session.post.reset_mock()
        client._login.reset_mock()
        self.assertFalse(await client.set_device_setting("INV1", {"operatedMode": 1}))
        self.assertEqual(session.post.call_count, 2)
        self.assertEqual(client._login.call_count, 1)

        session.post.reset_mock()
        client._login.reset_mock()
        with self.assertRaises(ValueError):
            await client.get_device_snapshot("INV1")
        self.assertEqual(session.post.call_count, 2)
        self.assertEqual(client._login.call_count, 1)

    async def test_auth_lock_serializes_concurrent_authentication(self):
        session = MagicMock()
        client = FelicitySolarAPI("user@example.com", "secret", session)
        login_calls = 0

        async def fake_login():
            nonlocal login_calls
            login_calls += 1
            await asyncio.sleep(0.01)
            client.bearer_token = "Bearer_fresh"
            from datetime import datetime, timedelta
            client.token_expiration = datetime.now() + timedelta(hours=1)

        client._refresh_token = AsyncMock(return_value=False)
        client._login = fake_login

        await asyncio.gather(
            client._ensure_authenticated(),
            client._ensure_authenticated(),
            client._ensure_authenticated(),
        )
        self.assertEqual(login_calls, 1)

    async def test_load_devices_serial_numbers_paginates_multiple_pages(self):
        page1 = {
            "code": 200,
            "data": {
                "totalPage": "2",
                "dataList": [{"deviceSn": f"SN{i:02d}"} for i in range(1, 13)],
            },
        }
        page2 = {
            "code": 200,
            "data": {
                "totalPage": "2",
                "dataList": [{"deviceSn": "SN12"}, {"deviceSn": "SN13"}, {"deviceSn": "SN14"}],
            },
        }
        session = MagicMock()
        session.post = MagicMock(side_effect=[_AsyncResponseCM(200, page1), _AsyncResponseCM(200, page2)])
        client = FelicitySolarAPI("user@example.com", "secret", session)
        client.bearer_token = "Bearer_tok"

        await client._load_devices_serial_numbers()
        self.assertEqual(len(client.devices_serial_numbers), 14)
        self.assertEqual(client.devices_serial_numbers[-1], "SN14")
        self.assertEqual(session.post.call_count, 2)

    async def test_get_device_warnings_filters_active_state_zero_by_default(self):
        session = MagicMock()
        session.get = MagicMock(return_value=_AsyncResponseCM(200, {"code": 200, "data": [{"warnMsg": "Active"}]}))
        client = FelicitySolarAPI("user@example.com", "secret", session)
        client._ensure_authenticated = AsyncMock()
        client.bearer_token = "Bearer_tok"

        warns = await client.get_device_warnings("INV1")
        self.assertEqual(warns, [{"warnMsg": "Active"}])
        _, kwargs = session.get.call_args
        self.assertEqual(kwargs["params"]["state"], "0")


class TestPhase2DynamicControls(unittest.IsolatedAsyncioTestCase):
    def test_parse_param_range(self):
        self.assertEqual(number_module._parse_param_range("40~70"), (40.0, 70.0))
        self.assertEqual(number_module._parse_param_range(" 48.0 ~ 60.5 "), (48.0, 60.5))
        self.assertIsNone(number_module._parse_param_range("70~40"))
        self.assertIsNone(number_module._parse_param_range("invalid"))
        self.assertIsNone(number_module._parse_param_range(None))

    async def test_get_device_setting_params_caches_by_model(self):
        payload = {
            "code": 200,
            "data": [{"fieldName": "maxChargedCurrent", "rang": "10~140", "unit": "A"}],
        }
        session = MagicMock()
        session.get = MagicMock(return_value=_AsyncResponseCM(200, payload))
        client = FelicitySolarAPI("user@example.com", "secret", session)
        client._ensure_authenticated = AsyncMock()
        client.bearer_token = "Bearer_tok"

        first = await client.get_device_setting_params("IVEM", "5048")
        second = await client.get_device_setting_params("IVEM", "5048")
        self.assertEqual(first, second)
        self.assertEqual(session.get.call_count, 1)

    async def test_conditional_control_creation_ivem_vs_trex(self):
        coord = MagicMock()
        coord.api = MagicMock(has_openapi_permissions=True)
        coord.data = {
            "IVEM01": {
                "type": DeviceTypeEnum.HYBRID_INVERTER,
                "modelName": "Felicity IVEM5048",
                "alias": "Garage Inverter",
                "settings": {
                    "maxChargedCurrent": "66",
                    "outputPriority": "2",
                    "overloadToBypass": "1",
                },
                "settingParams": [
                    {"fieldName": "maxChargedCurrent", "rang": "10~140"},
                ],
            }
        }
        hass = MagicMock()
        hass.data = {DOMAIN: {"entry1": coord}}
        entry = MagicMock(entry_id="entry1")

        added_numbers = []
        await number_module.async_setup_entry(hass, entry, added_numbers.extend)
        self.assertEqual([e.entity_description.key for e in added_numbers], ["maxChargedCurrent"])
        self.assertEqual(added_numbers[0]._attr_native_min_value, 10.0)
        self.assertEqual(added_numbers[0]._attr_native_max_value, 140.0)
        self.assertEqual(added_numbers[0]._attr_device_info["name"], "Garage Inverter")

        added_selects = []
        await select_module.async_setup_entry(hass, entry, added_selects.extend)
        self.assertEqual([e.entity_description.key for e in added_selects], ["outputPriority"])

        added_switches = []
        await switch_module.async_setup_entry(hass, entry, added_switches.extend)
        self.assertEqual([e.entity_description.key for e in added_switches], ["overloadToBypass"])


class TestPhase3PlantsAndPowerData(unittest.IsolatedAsyncioTestCase):
    async def test_coordinator_collects_plants_and_device_power_data(self):
        api_mock = MagicMock()
        api_mock.email = "user@example.com"
        api_mock.has_openapi_permissions = True
        api_mock.initialize = AsyncMock()
        api_mock.get_devices_serial_numbers = MagicMock(return_value=["INV1"])
        api_mock.get_device_snapshot = AsyncMock(
            return_value={
                "productTypeEnum": DeviceTypeEnum.HYBRID_INVERTER.value,
                "pvPower": "1200",
            }
        )
        api_mock.get_device_basic_info = AsyncMock(
            return_value={
                "alias": "Main House Inverter",
                "deviceModel": "IVEM5048",
                "firmwareVersion": "2.1.0",
                "type": "IVEM",
                "subType": "5048",
            }
        )
        api_mock.get_device_warnings = AsyncMock(return_value=[])
        api_mock.get_device_settings = AsyncMock(return_value={"maxChargedCurrent": "60"})
        api_mock.get_device_setting_params = AsyncMock(
            return_value=[{"fieldName": "maxChargedCurrent", "rang": "10~120"}]
        )
        api_mock.get_device_power_data = AsyncMock(
            return_value={"plantId": "P100", "smartLoadPower": "350", "microInvPower": "420"}
        )
        api_mock.get_plants_list = AsyncMock(
            return_value=[{"plantId": "P100", "plantName": "Home Solar", "timeZone": "UTC+01:00", "plantAuthority": 1}]
        )
        api_mock.get_plant_power_data = AsyncMock(
            return_value={"plantId": "P100", "pvPower": "2500", "gridPower": "-400", "emsSoc": "85"}
        )

        coord = FelicitySolarCoordinator.__new__(FelicitySolarCoordinator)
        coord.api = api_mock
        coord.data = {}
        coord.plants = {}
        coord.user_info = {}
        coord._unsupported_cells_logged = set()

        result = await coord._async_update_data()
        coord.data = result

        self.assertEqual(result["INV1"]["alias"], "Main House Inverter")
        self.assertEqual(result["INV1"]["plantId"], "P100")
        self.assertEqual(result["INV1"]["data"]["microInvPower"], 420.0)
        self.assertEqual(result["INV1"]["data"]["smartLoadPower"], 350.0)
        self.assertIn("P100", coord.plants)
        self.assertEqual(coord.plants["P100"]["data"]["pvPower"], 2500.0)
        self.assertEqual(coord.plants["P100"]["data"]["emsSoc"], 85)

        hass = MagicMock()
        hass.data = {DOMAIN: {"entry1": coord}}
        entry = MagicMock(entry_id="entry1")
        added_sensors = []
        await sensor_module.async_setup_entry(hass, entry, added_sensors.extend)

        plant_sensors = [e for e in added_sensors if e._attr_unique_id.startswith("plant_P100_")]
        self.assertEqual(len(plant_sensors), len(PLANT_DESCRIPTIONS))
        pv_sensor = next(e for e in plant_sensors if e.entity_description.key == "pvPower")
        self.assertEqual(pv_sensor.native_value, 2500.0)

        inv_sensor = next(e for e in added_sensors if e._attr_unique_id == "INV1_microInvPower")
        self.assertEqual(inv_sensor._attr_device_info.get("via_device"), ("felicity_solar", "plant_P100"))


class TestPhase4ServicesAndDiagnostics(unittest.IsolatedAsyncioTestCase):
    async def test_energy_and_plant_energy_pass_start_end_and_clamp_page_size(self):
        session = MagicMock()
        session.get = MagicMock(return_value=_AsyncResponseCM(200, {"code": 200, "data": {"records": []}}))
        client = FelicitySolarAPI("user@example.com", "secret", session)
        client._ensure_authenticated = AsyncMock()
        client.bearer_token = "Bearer_tok"

        await client.get_plant_energy_data(
            "P100",
            time_dimension="day",
            page_num=2,
            page_size=999,
            start_time="2026-09-01 00:00:00",
            end_time="2026-09-09 23:59:59",
        )
        _, kwargs = session.get.call_args
        self.assertEqual(kwargs["params"]["plantId"], "P100")
        self.assertEqual(kwargs["params"]["pageSize"], "300")
        self.assertEqual(kwargs["params"]["startTime"], "2026-09-01 00:00:00")
        self.assertEqual(kwargs["params"]["endTime"], "2026-09-09 23:59:59")

    async def test_diagnostics_redacts_all_secrets(self):
        api_mock = MagicMock()
        api_mock.has_openapi_permissions = True
        api_mock.get_user_info = AsyncMock(
            return_value={
                "userId": 42,
                "username": "secret_user",
                "orgId": 77,
                "orgCode": "ORG_SECRET",
                "orgName": "Felicity EU",
                "countryName": "France",
            }
        )
        coord = MagicMock()
        coord.api = api_mock
        coord.data = {
            "INV1": {
                "type": DeviceTypeEnum.HYBRID_INVERTER,
                "productTypeEnum": "HYBRID_INVERTER",
                "modelName": "Felicity IVEM",
                "alias": "Main",
                "firmwareVersion": "1.0",
                "typeCode": "IVEM",
                "subTypeCode": "5048",
                "plantId": "P100",
                "settings": {"maxChargedCurrent": "60"},
                "settingParams": [],
            }
        }
        coord.plants = {
            "P100": {"plantId": "P100", "plantName": "Home", "timeZone": "UTC+01:00", "plantAuthority": 1}
        }

        hass = MagicMock()
        hass.data = {DOMAIN: {"entry1": coord}}
        entry = MagicMock(
            entry_id="entry1",
            data={CONF_EMAIL: "user@example.com", CONF_PASSWORD: "super_secret_password", CONF_SERVER: SERVER_EUROPE},
            options={},
        )

        diag = await async_get_config_entry_diagnostics(hass, entry)
        self.assertEqual(diag["entry"]["data"][CONF_PASSWORD], REDACTED)
        self.assertEqual(diag["entry"]["data"][CONF_EMAIL], REDACTED)
        self.assertEqual(diag["api"]["user_info"]["username"], REDACTED)
        self.assertEqual(diag["api"]["user_info"]["userId"], REDACTED)
        self.assertEqual(diag["api"]["user_info"]["orgId"], REDACTED)
        self.assertEqual(diag["api"]["user_info"]["orgCode"], REDACTED)
        self.assertEqual(diag["api"]["user_info"]["orgName"], REDACTED)
        self.assertEqual(diag["api"]["user_info"]["countryName"], "France")
        self.assertEqual(diag["entry"]["resolved_node_code"], "EU")
        self.assertEqual(len(diag["devices"]), 1)
        self.assertEqual(diag["devices"][0]["alias"], REDACTED)
        self.assertEqual(diag["devices"][0]["modelName"], "Felicity IVEM")
        self.assertEqual(diag["devices"][0]["firmwareVersion"], "1.0")
        self.assertEqual(len(diag["plants"]), 1)
        self.assertEqual(diag["plants"][0]["plantName"], REDACTED)
        self.assertEqual(diag["plants"][0]["timeZone"], "UTC+01:00")

    def test_services_yaml_extended_schemas(self):
        services_path = REPO_ROOT / "custom_components" / "felicity_solar" / "services.yaml"
        text = services_path.read_text(encoding="utf-8")
        try:
            import yaml
        except ImportError:
            self.assertIn("query_plant_energy_data:", text)
            return
        parsed = yaml.safe_load(text)
        self.assertEqual(parsed["set_eco_rule"]["fields"]["rule_index"]["selector"]["number"]["max"], 10)
        self.assertIn("query_plant_energy_data", parsed)
        for field in ("start_time", "end_time", "page_num", "page_size"):
            self.assertIn(field, parsed["query_plant_energy_data"]["fields"])
        for svc in ("query_energy_data", "query_history_data"):
            for field in ("page_num", "page_size"):
                self.assertIn(field, parsed[svc]["fields"])
            self.assertNotIn("start_time", parsed[svc]["fields"])

    async def test_optional_endpoint_2001528_does_not_disable_global_openapi(self):
        session = MagicMock()
        session.get = MagicMock(return_value=_AsyncResponseCM(200, {"code": 2001528, "message": "No permission"}))
        client = FelicitySolarAPI("user@example.com", "secret", session)
        client._ensure_authenticated = AsyncMock()
        client.bearer_token = "Bearer_tok"
        client.has_openapi_permissions = True

        self.assertEqual(await client.get_user_info(), {})
        self.assertIs(client.has_openapi_permissions, True)
        self.assertIn("user_info", client._unsupported_optional_endpoints)

    def test_charging_priority_mapping_and_dynamic_select_options(self):
        cp_desc = next(d for d in select_module.SELECT_DESCRIPTIONS if d.key == "chargingPriority")
        self.assertEqual(cp_desc.options_map["Utility First"], 0)
        self.assertEqual(cp_desc.options_map["Solar First"], 1)

        parsed = select_module._parse_enum_options_from_range("100:100V 110:110V 120:120V")
        self.assertEqual(parsed, {"100V": 100, "110V": 110, "120V": 120})

    async def test_openapi_dedicated_login_and_401_disables_spam(self):
        session = MagicMock()
        session.post = MagicMock(
            return_value=_AsyncResponseCM(
                200,
                {
                    "code": 200,
                    "data": {
                        "token": "Bearer_openapi_jwt",
                        "refreshToken": "Bearer_openapi_refresh",
                    },
                },
            )
        )
        client = FelicitySolarAPI("user@example.com", "secret", session, base_url="https://shine-api-eu.felicitysolar.com")
        client._encrypt_openapi_password = MagicMock(return_value="enc_pw")
        with patch.object(api_module.jwt, "decode", return_value={"exp": 4102444800}):
            ok = await client._login_openapi()
        self.assertTrue(ok)
        self.assertEqual(client.openapi_bearer_token, "Bearer_openapi_jwt")
        self.assertEqual(client._openapi_headers()["Authorization"], "Bearer_openapi_jwt")
        self.assertIs(client.has_openapi_permissions, True)

        # HTTP 401 on OpenAPI login disables OpenAPI cleanly without raising
        session_401 = MagicMock()
        session_401.post = MagicMock(return_value=_AsyncResponseCM(401, {"status": 401, "error": "Unauthorized"}))
        client_401 = FelicitySolarAPI("user@example.com", "secret", session_401, base_url="https://shine-api-eu.felicitysolar.com")
        client_401._encrypt_openapi_password = MagicMock(return_value="enc_pw")
        self.assertFalse(await client_401._login_openapi())
        self.assertIs(client_401.has_openapi_permissions, False)

    async def test_enable_remote_controls_false_skips_all_control_entities(self):
        coord = MagicMock()
        coord.enable_remote_controls = False
        coord.api = MagicMock(has_openapi_permissions=True)
        coord.data = {
            "INV1": {
                "type": DeviceTypeEnum.HIGH_FREQUENCY_INVERTER,
                "settings": {"operatedMode": "0", "batteryMaxChargedCurrent": "50", "gridChargeEnable": "1"},
            }
        }
        hass = MagicMock()
        hass.data = {DOMAIN: {"entry1": coord}}
        entry = MagicMock(entry_id="entry1")

        added = []
        await number_module.async_setup_entry(hass, entry, added.extend)
        await select_module.async_setup_entry(hass, entry, added.extend)
        await switch_module.async_setup_entry(hass, entry, added.extend)
        self.assertEqual(added, [])

    async def test_shine_portal_fallback_read_and_write_when_openapi_disabled(self):
        session = MagicMock()
        session.post = MagicMock(
            side_effect=[
                # 1. get_shine_device_settings (raw Shine short keys, including 0.1V fixed-point 556 -> 55.6V and empty bcchi)
                _AsyncResponseCM(
                    200,
                    {"code": 200, "data": {"aorfre": "0", "batty": "3", "bchgv": "556", "bcvfg": "480", "bcchi": None, "opermo": "2"}},
                ),
                # 2. get_shine_setting_config (called inside get_shine_device_settings and cached)
                _AsyncResponseCM(
                    200,
                    {
                        "code": 200,
                        "data": {
                            "mapping": {
                                "fieldName": "f",
                                "name": "n",
                                "min": "mi",
                                "max": "ma",
                                "groupId": "g",
                                "paramType": "p",
                                "useType": "u",
                                "dataHandlerType": "d",
                            },
                            "compressMetadataList": [
                                {"f": "opermo", "n": "Work Mode", "g": "2", "p": 1, "u": 0, "d": 0},
                                {"f": "bchgv", "n": "Battery Charged Voltage", "mi": 48, "ma": 60, "g": "3", "p": 0, "u": 0, "d": 0},
                            ],
                        },
                    },
                ),
                # 3. set_shine_device_setting (select)
                _AsyncResponseCM(200, {"code": 200, "data": [{"id": 12345}]}),
                # 4. set_shine_device_setting (voltage scaled back x10)
                _AsyncResponseCM(200, {"code": 200, "data": [{"id": 12346}]}),
            ]
        )
        client = FelicitySolarAPI("user@example.com", "secret", session, base_url="https://shine-api-eu.felicitysolar.com")
        client._ensure_authenticated = AsyncMock()
        client._sync_shine_device_settings_live = AsyncMock(return_value=True)
        client.bearer_token = "Bearer_shine_jwt"
        client.has_openapi_permissions = False

        settings = await client.get_device_settings("INV1")
        client._sync_shine_device_settings_live.assert_awaited_once_with("INV1")
        self.assertEqual(settings["acOutputRatedFrequency"], "0")
        self.assertEqual(settings["batteryModel"], "3")
        self.assertEqual(settings["batteryChargedVoltage"], 55.6)
        self.assertEqual(settings["batteryFloatingChargedVoltage"], 48.0)
        self.assertEqual(settings["operatedMode"], "2")
        self.assertNotIn("batteryMaxChargedCurrent", settings)
        self.assertIs(client.has_shine_control, True)

        ok = await client.set_device_setting("INV1", {"operatedMode": 1})
        self.assertTrue(ok)
        # Verify Shine create_setting_command translated operatedMode -> opermo with groupId "2"
        _, kwargs = session.post.call_args
        self.assertEqual(kwargs["json"]["deviceSn"], "INV1")
        self.assertEqual(kwargs["json"]["deviceCommands"][0]["fieldName"], "opermo")
        self.assertEqual(kwargs["json"]["deviceCommands"][0]["groupId"], "2")
        self.assertEqual(kwargs["json"]["deviceCommands"][0]["fieldValue"], 1)
        self.assertEqual(kwargs["json"]["realContentParam"], ["opermo"])

        # Verify writing 56.2 V scales back to 562 (0.1V fixed-point) on wire
        ok_v = await client.set_device_setting("INV1", {"batteryChargedVoltage": 56.2})
        self.assertTrue(ok_v)
        _, kwargs_v = session.post.call_args
        self.assertEqual(kwargs_v["json"]["deviceCommands"][0]["fieldName"], "bchgv")
        self.assertEqual(kwargs_v["json"]["deviceCommands"][0]["fieldValue"], 562)

    async def test_shine_refuses_missing_metadata_and_eco_rules(self):
        session = MagicMock()
        session.post = MagicMock()
        client = FelicitySolarAPI("user@example.com", "secret", session, base_url="https://shine-api-eu.felicitysolar.com")
        client._ensure_authenticated = AsyncMock()
        client.has_openapi_permissions = False
        client.has_shine_control = True
        client._shine_setting_config_cache["INV1"] = {
            "partialField": {"groupId": "1", "paramType": 0},
            "ecoRule1": {"groupId": "2", "paramType": 1, "useType": 0, "dataHandlerType": 0},
        }

        self.assertFalse(await client.set_device_setting("INV1", {"unknownField": 1}))
        self.assertFalse(await client.set_device_setting("INV1", {"partialField": 1}))
        self.assertFalse(await client.set_device_setting("INV1", {"ecoRule1": {"ruleMode": 1}}))
        session.post.assert_not_called()

    async def test_api_refuses_forbidden_destructive_keys(self):
        session = MagicMock()
        session.post = MagicMock()
        client = FelicitySolarAPI("user@example.com", "secret", session)
        client.has_openapi_permissions = True
        client.openapi_bearer_token = "Bearer_tok"

        for key in (
            "factoryReset",
            "factory_reset",
            "clearEventLog",
            "clearEnergyStorageLog",
            "clearARCFault",
            "faultClearanceAndRestart",
        ):
            with self.subTest(key=key):
                self.assertFalse(await client.set_device_setting("INV1", {key: 1}))
        session.post.assert_not_called()

    async def test_set_device_setting_registered_as_admin_and_blocks_destructive_and_shine_eco(self):
        from custom_components.felicity_solar import SERVICE_SET_ECO_RULE, SERVICE_SET_SETTING, async_setup_entry

        hass = MagicMock()
        hass.data = {}
        hass.config_entries.async_forward_entry_setups = AsyncMock()
        hass.services.has_service = MagicMock(return_value=False)
        registered_handlers = {}
        admin_handlers = {}

        def _fake_register(domain, service, handler, **kwargs):
            registered_handlers[service] = handler

        def _fake_admin_register(h, domain, service, handler, **kwargs):
            admin_handlers[service] = handler

        hass.services.async_register = MagicMock(side_effect=_fake_register)

        entry = MagicMock()
        entry.entry_id = "entry_admin_test"
        entry.data = {CONF_EMAIL: "user@example.com", CONF_PASSWORD: "pw"}
        entry.options = {}
        entry.add_update_listener = MagicMock(return_value=lambda: None)
        entry.async_on_unload = MagicMock()

        coord = FelicitySolarCoordinator.__new__(FelicitySolarCoordinator)
        coord.api = MagicMock()
        coord.api.has_openapi_permissions = False
        coord.api.get_devices_serial_numbers = MagicMock(return_value=["INV1"])
        coord.api.set_device_setting = AsyncMock(return_value=True)
        coord.data = {"INV1": {"type": DeviceTypeEnum.HYBRID_INVERTER}}
        coord.async_config_entry_first_refresh = AsyncMock()
        coord.async_request_refresh = AsyncMock()

        with (
            patch("custom_components.felicity_solar.FelicitySolarCoordinator", return_value=coord),
            patch("custom_components.felicity_solar.async_register_admin_service", side_effect=_fake_admin_register),
        ):
            self.assertTrue(await async_setup_entry(hass, entry))

        self.assertIn(SERVICE_SET_SETTING, admin_handlers)
        self.assertNotIn(SERVICE_SET_SETTING, registered_handlers)
        self.assertIn(SERVICE_SET_ECO_RULE, registered_handlers)

        res_forbidden = await admin_handlers[SERVICE_SET_SETTING](
            MagicMock(data={"device_sn": "INV1", "params": {"factoryReset": 1}})
        )
        self.assertFalse(res_forbidden["success"])
        coord.api.set_device_setting.assert_not_awaited()

        res_eco = await registered_handlers[SERVICE_SET_ECO_RULE](
            MagicMock(data={"device_sn": "INV1", "rule_index": 1, "rule_mode": 1})
        )
        self.assertFalse(res_eco["success"])
        coord.api.set_device_setting.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
