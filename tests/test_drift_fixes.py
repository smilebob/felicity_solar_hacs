import re
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _ensure_ha_mocks() -> None:
    """Install minimal Home Assistant mocks when running outside an HA venv."""
    if "homeassistant.exceptions" not in sys.modules:
        ha_exceptions = types.ModuleType("homeassistant.exceptions")

        class ConfigEntryAuthFailed(Exception):
            pass

        ha_exceptions.ConfigEntryAuthFailed = ConfigEntryAuthFailed
        sys.modules["homeassistant.exceptions"] = ha_exceptions

    if "homeassistant.core" in sys.modules:
        ha_const = sys.modules["homeassistant.const"]
        if not hasattr(ha_const, "UnitOfFrequency"):
            ha_const.UnitOfFrequency = MagicMock()
            ha_const.UnitOfFrequency.HERTZ = "Hz"
        if not hasattr(ha_const, "UnitOfApparentPower"):
            ha_const.UnitOfApparentPower = MagicMock()
            ha_const.UnitOfApparentPower.VOLT_AMPERE = "VA"
        return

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
    ha_const.UnitOfElectricPotential = MagicMock()
    ha_const.UnitOfElectricPotential.VOLT = "V"
    ha_const.UnitOfElectricPotential.MILLIVOLT = "mV"
    ha_const.UnitOfElectricCurrent = MagicMock()
    ha_const.UnitOfElectricCurrent.AMPERE = "A"
    ha_const.UnitOfPower = MagicMock()
    ha_const.UnitOfPower.WATT = "W"
    ha_const.UnitOfPower.KILO_WATT = "kW"
    ha_const.UnitOfEnergy = MagicMock()
    ha_const.UnitOfEnergy.KILO_WATT_HOUR = "kWh"
    ha_const.UnitOfTemperature = MagicMock()
    ha_const.UnitOfTemperature.CELSIUS = "°C"
    ha_const.UnitOfFrequency = MagicMock()
    ha_const.UnitOfFrequency.HERTZ = "Hz"
    ha_const.UnitOfApparentPower = MagicMock()
    ha_const.UnitOfApparentPower.VOLT_AMPERE = "VA"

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

        @property
        def available(self):
            return True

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


_ensure_ha_mocks()
from tests._ha_mocks import ensure_ha_helper_mocks

ensure_ha_helper_mocks()

from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.felicity_solar import api as api_module
from custom_components.felicity_solar.api import DeviceTypeEnum, FelicitySolarAPI
from custom_components.felicity_solar.coordinator import FelicitySolarCoordinator
from custom_components.felicity_solar.sensors_battery import (
    BATTERY_DESCRIPTIONS,
    FelicityBatterySensor,
)
from custom_components.felicity_solar.sensors_inverter import INVERTER_DESCRIPTIONS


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


def _make_coordinator(api_mock: MagicMock) -> FelicitySolarCoordinator:
    coord = FelicitySolarCoordinator.__new__(FelicitySolarCoordinator)
    coord.api = api_mock
    coord.data = {}
    coord._unsupported_cells_logged = set()
    return coord


class TestDriftFixes(unittest.IsolatedAsyncioTestCase):
    async def test_battery_warn_msg_key_alignment(self):
        sn = "BAT123"
        api_mock = MagicMock()
        api_mock.email = "user@example.com"
        api_mock.initialize = AsyncMock()
        api_mock.get_devices_serial_numbers = MagicMock(return_value=[sn])
        api_mock.get_device_snapshot = AsyncMock(
            return_value={
                "productTypeEnum": DeviceTypeEnum.LITHIUM_BATTERY_PACK,
                "battVolt": "51.2",
                "battSoc": "80",
            }
        )
        api_mock.get_device_basic_info = AsyncMock(return_value={"firmwareVersion": "1.2"})
        api_mock.get_device_warnings = AsyncMock(return_value=[{"warnMsg": "Over Voltage"}])

        coord = _make_coordinator(api_mock)
        result = await coord._async_update_data()
        coord.data = result

        self.assertEqual(result[sn]["data"].get("warnMsg"), "Over Voltage")
        warn_desc = next(d for d in BATTERY_DESCRIPTIONS if d.key == "warnMsg")
        sensor = FelicityBatterySensor(coord, sn, warn_desc)
        self.assertEqual(sensor.native_value, "Over Voltage")

    async def test_login_raises_felicity_auth_error_on_bad_credentials(self):
        self.assertTrue(
            hasattr(api_module, "FelicityAuthError"),
            "api.py must define FelicityAuthError",
        )
        auth_err_cls = api_module.FelicityAuthError
        self.assertTrue(issubclass(auth_err_cls, ValueError))

        for code in (1002006, 1002001):
            session = MagicMock()
            session.post = MagicMock(
                return_value=_AsyncResponseCM(200, {"code": code, "message": "auth error"})
            )
            client = FelicitySolarAPI("user@example.com", "secret", session)
            client._generate_password_hash = AsyncMock(return_value="encrypted")

            with self.assertRaises(auth_err_cls):
                await client._login()

    async def test_coordinator_raises_config_entry_auth_failed_on_initialize(self):
        self.assertTrue(
            hasattr(api_module, "FelicityAuthError"),
            "api.py must define FelicityAuthError",
        )
        api_mock = MagicMock()
        api_mock.email = "user@example.com"
        api_mock.initialize = AsyncMock(side_effect=api_module.FelicityAuthError("Wrong password"))
        coord = _make_coordinator(api_mock)

        with self.assertRaises(ConfigEntryAuthFailed):
            await coord._async_update_data()

    async def test_coordinator_raises_config_entry_auth_failed_from_per_device_call(self):
        self.assertTrue(
            hasattr(api_module, "FelicityAuthError"),
            "api.py must define FelicityAuthError",
        )
        sn = "INV123"
        api_mock = MagicMock()
        api_mock.email = "user@example.com"
        api_mock.initialize = AsyncMock()
        api_mock.get_devices_serial_numbers = MagicMock(return_value=[sn])
        api_mock.get_device_snapshot = AsyncMock(
            side_effect=api_module.FelicityAuthError("Wrong password")
        )
        coord = _make_coordinator(api_mock)

        with self.assertRaises(ConfigEntryAuthFailed):
            await coord._async_update_data()

    async def test_coordinator_raises_update_failed_for_non_auth_errors(self):
        api_mock = MagicMock()
        api_mock.email = "user@example.com"
        api_mock.initialize = AsyncMock(side_effect=RuntimeError("network down"))
        coord = _make_coordinator(api_mock)

        with self.assertRaises(UpdateFailed):
            await coord._async_update_data()

    async def test_openapi_methods_propagate_felicity_auth_error_on_token_expiry(self):
        cases = (
            ("get_device_basic_info", ("INV123",), "get"),
            ("get_device_warnings", ("INV123",), "get"),
            ("get_device_settings", ("INV123",), "get"),
            ("set_device_setting", ("INV123", {"operatedMode": 1}), "post"),
            ("get_device_energy_data", ("INV123",), "get"),
            ("get_device_history_data", ("INV123",), "get"),
        )
        for method_name, args, http_verb in cases:
            with self.subTest(method=method_name):
                session = MagicMock()
                setattr(
                    session,
                    http_verb,
                    MagicMock(return_value=_AsyncResponseCM(200, {"code": 999, "message": "expired"})),
                )
                client = FelicitySolarAPI("user@example.com", "secret", session)
                client._ensure_authenticated = AsyncMock()
                client._login = AsyncMock(side_effect=api_module.FelicityAuthError("Wrong password"))
                client.bearer_token = "Bearer_test"

                with self.assertRaises(api_module.FelicityAuthError):
                    await getattr(client, method_name)(*args)

    async def test_set_device_setting_2001528_disables_openapi_permissions(self):
        session = MagicMock()
        session.post = MagicMock(
            return_value=_AsyncResponseCM(200, {"code": 2001528, "message": "No permission"})
        )
        client = FelicitySolarAPI("user@example.com", "secret", session)
        client._ensure_authenticated = AsyncMock()
        client.bearer_token = "Bearer_test"

        first = await client.set_device_setting("INV123", {"operatedMode": 1})
        self.assertFalse(first)
        self.assertIs(client.has_openapi_permissions, False)
        self.assertEqual(session.post.call_count, 1)

        second = await client.set_device_setting("INV123", {"operatedMode": 1})
        self.assertFalse(second)
        self.assertEqual(session.post.call_count, 1)

    def test_inverter_grid_frequency_l2_l3_and_exact_sensor_counts(self):
        self.assertEqual(len(BATTERY_DESCRIPTIONS), 50)
        self.assertEqual(len(INVERTER_DESCRIPTIONS), 108)

        desc_map = {d.key: d for d in INVERTER_DESCRIPTIONS}
        for key in ("acGridFrequencyL2", "acGridFrequencyL3", "microInvPower"):
            self.assertIn(key, desc_map)
            self.assertIs(desc_map[key].entity_registry_enabled_default, False)

    def test_services_yaml_documents_all_set_eco_rule_optional_fields(self):
        services_path = REPO_ROOT / "custom_components" / "felicity_solar" / "services.yaml"
        text = services_path.read_text(encoding="utf-8")
        match = re.search(r"(?ms)^set_eco_rule:\n(.*?)(?=^\S|\Z)", text)
        self.assertIsNotNone(match, "set_eco_rule section not found in services.yaml")
        block = match.group(1)
        expected = ("voltage", "start_day", "stop_day", "days_of_effective_week")
        for field in expected:
            self.assertRegex(block, rf"(?m)^\s+{field}:")

        try:
            import yaml
        except ImportError:
            return
        parsed = yaml.safe_load(text)
        fields = parsed["set_eco_rule"]["fields"]
        for field in expected:
            self.assertIn(field, fields)
        self.assertEqual(fields["voltage"]["selector"]["number"]["min"], 48)
        self.assertEqual(fields["voltage"]["selector"]["number"]["max"], 60)
        self.assertEqual(fields["start_day"]["example"], "01:01")
        self.assertEqual(fields["stop_day"]["example"], "12:31")
        week_values = [opt["value"] for opt in fields["days_of_effective_week"]["selector"]["select"]["options"]]
        self.assertEqual(
            week_values,
            ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"],
        )


if __name__ == "__main__":
    unittest.main()
