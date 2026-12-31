import json
import sys
import tempfile
import types
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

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

    if "voluptuous" not in sys.modules:
        try:
            import voluptuous  # noqa: F401
        except ImportError:
            vol = types.ModuleType("voluptuous")
            vol.Schema = lambda x: x
            vol.Required = lambda key, default=None: key
            vol.Optional = lambda key, default=None: key
            sys.modules["voluptuous"] = vol

    if "aiohttp" not in sys.modules or isinstance(sys.modules["aiohttp"], MagicMock):
        aiohttp_mod = sys.modules.get("aiohttp")
        if aiohttp_mod is None:
            aiohttp_mod = types.ModuleType("aiohttp")
            sys.modules["aiohttp"] = aiohttp_mod
        if not isinstance(getattr(aiohttp_mod, "ClientError", None), type):
            class ClientError(Exception):
                pass
            aiohttp_mod.ClientError = ClientError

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

    # Ensure config_flow dependencies exist on mocked homeassistant modules
    ha_core = sys.modules["homeassistant.core"]
    if not hasattr(ha_core, "callback"):
        ha_core.callback = lambda fn: fn

    ha_config = sys.modules["homeassistant.config_entries"]
    if not hasattr(ha_config, "ConfigFlow"):
        class ConfigFlow:
            def __init_subclass__(cls, domain=None, **kwargs):
                super().__init_subclass__(**kwargs)
                cls.domain = domain

            def async_show_form(self, **kwargs):
                return {"type": "form", **kwargs}

            def async_create_entry(self, **kwargs):
                return {"type": "create_entry", **kwargs}

            def async_abort(self, **kwargs):
                return {"type": "abort", **kwargs}

        class OptionsFlow:
            @property
            def config_entry(self):
                return self._mock_config_entry

            def async_show_form(self, **kwargs):
                return {"type": "form", **kwargs}

            def async_create_entry(self, **kwargs):
                return {"type": "create_entry", **kwargs}

        ha_config.ConfigFlow = ConfigFlow
        ha_config.OptionsFlow = OptionsFlow

    sys.modules["homeassistant"].config_entries = ha_config
    if "homeassistant.helpers.selector" not in sys.modules:
        ha_selector = types.ModuleType("homeassistant.helpers.selector")
        ha_selector.SelectSelector = MagicMock()
        ha_selector.BooleanSelector = MagicMock()
        ha_selector.SelectSelectorConfig = MagicMock()
        ha_selector.SelectSelectorMode = MagicMock()
        ha_selector.TextSelector = MagicMock()
        ha_selector.TextSelectorConfig = MagicMock()
        ha_selector.TextSelectorType = MagicMock()
        ha_selector.NumberSelector = MagicMock()
        ha_selector.NumberSelectorConfig = MagicMock()
        ha_selector.NumberSelectorMode = MagicMock()
        sys.modules["homeassistant.helpers.selector"] = ha_selector
        sys.modules["homeassistant.helpers"].selector = ha_selector


_ensure_ha_mocks()
from tests._ha_mocks import AbortFlow, FakeStore, ensure_ha_helper_mocks

ensure_ha_helper_mocks()

import aiohttp
from homeassistant.exceptions import ConfigEntryAuthFailed

from custom_components.felicity_solar import async_remove_entry, async_unload_entry, async_update_options
from custom_components.felicity_solar.api import (
    DEFAULT_RSA_PUBLIC_KEY,
    FelicityAuthError,
    FelicityServerRegionError,
    FelicitySolarAPI,
)
from custom_components.felicity_solar.config_flow import (
    FelicitySolarConfigFlow,
    FelicitySolarOptionsFlowHandler,
    _validate_credentials,
)
from custom_components.felicity_solar.const import (
    CONF_CUSTOM_SERVER_URL,
    CONF_EMAIL,
    CONF_PASSWORD,
    CONF_SERVER,
    CONF_UPDATE_INTERVAL,
    DEFAULT_SERVER,
    DOMAIN,
    SERVER_EUROPE,
    SERVER_INTERNATIONAL,
    SERVER_URLS,
    resolve_entry_server_url,
    resolve_server_url,
)
from custom_components.felicity_solar.coordinator import FelicitySolarCoordinator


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


class TestServerSelection(unittest.IsolatedAsyncioTestCase):
    def test_resolve_server_url_presets_and_custom(self):
        self.assertEqual(resolve_server_url(), SERVER_URLS[DEFAULT_SERVER])
        self.assertEqual(resolve_server_url(SERVER_INTERNATIONAL), "https://shine-api.felicitysolar.com")
        self.assertEqual(resolve_server_url(SERVER_EUROPE), "https://shine-api-eu.felicitysolar.com")
        self.assertEqual(
            resolve_server_url(SERVER_INTERNATIONAL, "  https://open-api.felicitysolar.com/  "),
            "https://open-api.felicitysolar.com",
        )
        for bad_url in (
            "http://open-api-eu.felicitysolar.com",
            "ftp://example.com",
            "not-a-url",
            "https://",
            "https://example.com?a=1",
            "https://example.com#frag",
            "https://example.com;params",
            "https://user:pass@example.com",
            "https://foo bar.com",
        ):
            with self.subTest(bad_url=bad_url):
                with self.assertRaises(ValueError):
                    resolve_server_url(SERVER_INTERNATIONAL, bad_url)

    def test_resolve_entry_server_url_options_precedence_and_clear(self):
        # Legacy entry without server keys defaults to International
        self.assertEqual(resolve_entry_server_url({"email": "a@b.com"}, {}), SERVER_URLS[SERVER_INTERNATIONAL])

        # Options override data
        data = {CONF_SERVER: SERVER_INTERNATIONAL, CONF_CUSTOM_SERVER_URL: "https://open-api.felicitysolar.com"}
        options = {CONF_SERVER: SERVER_EUROPE, CONF_CUSTOM_SERVER_URL: ""}
        # Clearing custom_server_url to "" in options must NOT resurrect entry.data's custom URL
        self.assertEqual(resolve_entry_server_url(data, options), SERVER_URLS[SERVER_EUROPE])

        # Custom URL in options takes precedence
        options_custom = {CONF_SERVER: SERVER_EUROPE, CONF_CUSTOM_SERVER_URL: "https://custom.felicitysolar.com/"}
        self.assertEqual(resolve_entry_server_url(data, options_custom), "https://custom.felicitysolar.com")

    def test_api_derives_all_endpoints_from_base_url(self):
        eu_client = FelicitySolarAPI("user@example.com", "pw", MagicMock(), base_url="https://shine-api-eu.felicitysolar.com/")
        self.assertEqual(eu_client.base_url, "https://shine-api-eu.felicitysolar.com")
        self.assertEqual(eu_client.openapi_base_url, "https://open-api-eu.felicitysolar.com")
        self.assertEqual(eu_client.node_code, "EU")
        self.assertEqual(eu_client.API_URL_DEVICE_LIST, "https://shine-api-eu.felicitysolar.com/device/list_device_all_type")
        self.assertEqual(eu_client.API_URL_DEVICE_SNAPSHOT, "https://shine-api-eu.felicitysolar.com/device/get_device_snapshot")
        self.assertEqual(eu_client.API_URL_USER_LOGIN, "https://shine-api-eu.felicitysolar.com/userlogin")
        self.assertEqual(eu_client.API_URL_OPENAPI_LOGIN, "https://open-api-eu.felicitysolar.com/openApi/sec/login")
        self.assertEqual(eu_client.API_URL_REFRESH_TOKEN, "https://open-api-eu.felicitysolar.com/openApi/sec/refreshToken")
        self.assertEqual(eu_client.API_URL_DEVICE_BASIC, "https://open-api-eu.felicitysolar.com/openApi/data/deviceDataBasic/")
        self.assertEqual(eu_client.API_URL_DEVICE_WARN, "https://open-api-eu.felicitysolar.com/openApi/data/deviceDataWarn/")
        self.assertEqual(eu_client.API_URL_DEVICE_SETTING, "https://open-api-eu.felicitysolar.com/openApi/cmd/deviceSetting")
        self.assertEqual(eu_client.API_URL_DEVICE_SETTING_QUERY, "https://open-api-eu.felicitysolar.com/openApi/cmd/deviceSetting/")
        self.assertEqual(eu_client.API_URL_DEVICE_ENERGY, "https://open-api-eu.felicitysolar.com/openApi/data/deviceDataEnergy")
        self.assertEqual(eu_client.API_URL_DEVICE_HISTORY, "https://open-api-eu.felicitysolar.com/openApi/data/deviceDataHistory/")

    async def test_token_cache_isolated_by_email_and_base_url(self):
        FakeStore._registry.clear()
        future_exp = datetime.now() + timedelta(hours=2)
        store_intl = FakeStore(MagicMock(), 1, "felicity_solar.entry_intl.tokens")
        store_eu = FakeStore(MagicMock(), 1, "felicity_solar.entry_eu.tokens")

        intl_client = FelicitySolarAPI(
            "same@example.com", "pw", MagicMock(), base_url=SERVER_URLS[SERVER_INTERNATIONAL], store=store_intl
        )
        intl_client.bearer_token = "Bearer_INTL"
        intl_client.refresh_token = "Refresh_INTL"
        intl_client.token_expiration = future_exp
        await intl_client._save_token_cache()

        # EU client for the SAME email pointing at the SAME store must NOT load the International token
        eu_client_same_store = FelicitySolarAPI(
            "same@example.com", "pw", MagicMock(), base_url=SERVER_URLS[SERVER_EUROPE], store=store_intl
        )
        await eu_client_same_store._load_token_cache()
        self.assertIsNone(eu_client_same_store.bearer_token)

        # Save EU token in its own entry store and verify both coexist independently
        eu_client = FelicitySolarAPI(
            "same@example.com", "pw", MagicMock(), base_url=SERVER_URLS[SERVER_EUROPE], store=store_eu
        )
        eu_client.bearer_token = "Bearer_EU"
        eu_client.refresh_token = "Refresh_EU"
        eu_client.token_expiration = future_exp
        await eu_client._save_token_cache()

        intl_reload = FelicitySolarAPI(
            "same@example.com", "pw", MagicMock(), base_url=SERVER_URLS[SERVER_INTERNATIONAL], store=store_intl
        )
        await intl_reload._load_token_cache()
        self.assertEqual(intl_reload.bearer_token, "Bearer_INTL")

        eu_reload = FelicitySolarAPI(
            "same@example.com", "pw", MagicMock(), base_url=SERVER_URLS[SERVER_EUROPE], store=store_eu
        )
        await eu_reload._load_token_cache()
        self.assertEqual(eu_reload.bearer_token, "Bearer_EU")

        # Legacy list format (without baseUrl) matches International only, never Europe
        legacy_store = FakeStore(MagicMock(), 1, "felicity_solar.legacy.tokens")
        await legacy_store.async_save(
            [{"email": "legacy@example.com", "bearer": "Bearer_LEGACY", "refreshToken": "R", "exp": int(future_exp.timestamp() * 1000)}]
        )
        legacy_intl = FelicitySolarAPI(
            "legacy@example.com", "pw", MagicMock(), base_url=SERVER_URLS[SERVER_INTERNATIONAL], store=legacy_store
        )
        await legacy_intl._load_token_cache()
        self.assertEqual(legacy_intl.bearer_token, "Bearer_LEGACY")

        legacy_eu = FelicitySolarAPI(
            "legacy@example.com", "pw", MagicMock(), base_url=SERVER_URLS[SERVER_EUROPE], store=legacy_store
        )
        await legacy_eu._load_token_cache()
        self.assertIsNone(legacy_eu.bearer_token)

    async def test_async_remove_entry_deletes_token_store(self):
        FakeStore._registry.clear()
        entry = MagicMock(entry_id="entry_del_1")
        hass = MagicMock()
        store = FakeStore(hass, 1, "felicity_solar.entry_del_1.tokens")
        await store.async_save({"email": "a@b.com", "bearer": "tok"})
        self.assertIn("felicity_solar.entry_del_1.tokens", FakeStore._registry)

        await async_remove_entry(hass, entry)
        self.assertNotIn("felicity_solar.entry_del_1.tokens", FakeStore._registry)

    async def test_login_1006062_raises_region_error_and_triggers_reauth(self):
        session = MagicMock()
        session.post = MagicMock(
            return_value=_AsyncResponseCM(
                200,
                {"code": 1006062, "message": "Due to an upgrade of the Fsolar server, please update your app"},
            )
        )
        client = FelicitySolarAPI("user@example.com", "pw", session)
        client._generate_password_hash = AsyncMock(return_value="enc")

        with self.assertRaises(FelicityServerRegionError) as ctx:
            await client._login()
        self.assertIsInstance(ctx.exception, FelicityAuthError)
        self.assertEqual(session.post.call_args.kwargs["headers"]["Node"], "INT")

        # Device list sends Node header and handles 999 re-auth + 1006062 region error
        eu_session = MagicMock()
        eu_session.post = MagicMock(
            side_effect=[
                _AsyncResponseCM(200, {"code": 999, "message": "expired"}),
                _AsyncResponseCM(200, {"code": 200, "data": {"dataList": [{"deviceSn": "SN_EU_1"}]}}),
            ]
        )
        eu_client = FelicitySolarAPI("user@example.com", "pw", eu_session, base_url=SERVER_URLS[SERVER_EUROPE], node_code="EU")
        eu_client.bearer_token = "Bearer_old"
        eu_client._login = AsyncMock()
        await eu_client._load_devices_serial_numbers()
        eu_client._login.assert_awaited_once()
        self.assertEqual(eu_client.devices_serial_numbers, ["SN_EU_1"])
        self.assertEqual(eu_session.post.call_args.kwargs["headers"]["Node"], "EU")

        coord = FelicitySolarCoordinator.__new__(FelicitySolarCoordinator)
        coord.api = MagicMock()
        coord.api.email = "user@example.com"
        coord.api.initialize = AsyncMock(side_effect=ctx.exception)
        coord.data = {}
        coord._unsupported_cells_logged = set()

        with self.assertRaises(ConfigEntryAuthFailed):
            await coord._async_update_data()

    async def test_rsa_public_key_fallback_when_scrape_fails(self):
        client = FelicitySolarAPI("user@example.com", "pw", MagicMock())
        client._extract_public_key = AsyncMock(side_effect=RuntimeError("scrape failed"))

        fake_cipher = MagicMock()
        fake_cipher.encrypt = MagicMock(return_value=b"cipherbytes")
        with (
            patch("custom_components.felicity_solar.api.RSA.import_key", return_value="KEY") as mock_import,
            patch("custom_components.felicity_solar.api.PKCS1_v1_5.new", return_value=fake_cipher),
        ):
            encoded = await client._generate_password_hash("secret")

        mock_import.assert_called_once_with(DEFAULT_RSA_PUBLIC_KEY)
        self.assertEqual(encoded, "Y2lwaGVyYnl0ZXM=")

    async def test_async_update_options_reloads_on_server_change_or_missing_coordinator(self):
        hass = MagicMock()
        hass.config_entries = MagicMock()
        hass.config_entries.async_reload = AsyncMock()
        hass.data = {DOMAIN: {}}

        entry = MagicMock()
        entry.entry_id = "entry_1"
        entry.data = {CONF_SERVER: SERVER_INTERNATIONAL, CONF_CUSTOM_SERVER_URL: ""}
        entry.options = {CONF_UPDATE_INTERVAL: 60, CONF_SERVER: SERVER_EUROPE, CONF_CUSTOM_SERVER_URL: ""}

        # 1. Missing coordinator -> reloads entry
        await async_update_options(hass, entry)
        hass.config_entries.async_reload.assert_awaited_once_with("entry_1")

        # 2. Coordinator present with different base_url -> reloads entry
        hass.config_entries.async_reload.reset_mock()
        coord = FelicitySolarCoordinator.__new__(FelicitySolarCoordinator)
        coord.api = MagicMock()
        coord.api.base_url = SERVER_URLS[SERVER_INTERNATIONAL]
        coord.async_request_refresh = AsyncMock()
        hass.data[DOMAIN]["entry_1"] = coord

        await async_update_options(hass, entry)
        hass.config_entries.async_reload.assert_awaited_once_with("entry_1")
        coord.async_request_refresh.assert_not_awaited()

        # 3. Coordinator present with SAME base_url and node_code -> updates interval & refreshes without reload
        hass.config_entries.async_reload.reset_mock()
        coord.api.base_url = SERVER_URLS[SERVER_EUROPE]
        coord.api.node_code = "EU"
        await async_update_options(hass, entry)
        hass.config_entries.async_reload.assert_not_awaited()
        self.assertEqual(coord.update_interval.total_seconds(), 60)
        coord.async_request_refresh.assert_awaited_once()

    async def test_validate_credentials_error_mapping_keeps_shared_session_open(self):
        cases = (
            (None, None),
            (FelicityServerRegionError("1006062"), "wrong_server"),
            (FelicityAuthError("bad pw"), "invalid_auth"),
            (aiohttp.ClientError("dns fail"), "cannot_connect"),
            (TimeoutError("timeout"), "cannot_connect"),
            (RuntimeError("boom"), "unknown"),
        )
        for exc, expected in cases:
            with self.subTest(exc=type(exc).__name__ if exc else "ok"):
                session = MagicMock()
                session.close = AsyncMock()
                api_instance = MagicMock()
                api_instance.initialize = AsyncMock(side_effect=exc)
                with (
                    patch("custom_components.felicity_solar.config_flow.async_get_clientsession", return_value=session),
                    patch("custom_components.felicity_solar.config_flow.FelicitySolarAPI", return_value=api_instance) as mock_api_cls,
                ):
                    result = await _validate_credentials(MagicMock(), "a@b.com", "pw", SERVER_URLS[SERVER_EUROPE], "EU")
                self.assertEqual(result, expected)
                mock_api_cls.assert_called_once_with("a@b.com", "pw", session, base_url=SERVER_URLS[SERVER_EUROPE], node_code="EU")
                session.close.assert_not_awaited()

        # Unloading an entry must NOT close HA's shared aiohttp session either
        shared_session = MagicMock()
        shared_session.close = AsyncMock()
        coord = MagicMock()
        coord._session = shared_session
        hass = MagicMock()
        hass.data = {DOMAIN: {"entry_1": coord}}
        hass.config_entries.async_unload_platforms = AsyncMock(return_value=True)
        hass.services.has_service = MagicMock(return_value=False)
        entry = MagicMock(entry_id="entry_1", data={CONF_EMAIL: "a@b.com"})
        self.assertTrue(await async_unload_entry(hass, entry))
        shared_session.close.assert_not_awaited()

    async def test_config_flow_user_step_validation_and_creation(self):
        flow = FelicitySolarConfigFlow()
        flow.hass = MagicMock()
        flow.async_set_unique_id = AsyncMock()
        flow._abort_if_unique_id_configured = MagicMock()

        # Invalid custom URL rejected before network call
        res_bad = await flow.async_step_user({
            CONF_EMAIL: "a@b.com",
            CONF_PASSWORD: "pw",
            CONF_SERVER: SERVER_INTERNATIONAL,
            CONF_CUSTOM_SERVER_URL: "http://insecure.example.com",
        })
        self.assertEqual(res_bad["type"], "form")
        self.assertEqual(res_bad["errors"], {"base": "invalid_server_url"})

        # Region error surfaced as wrong_server
        with patch("custom_components.felicity_solar.config_flow._validate_credentials", AsyncMock(return_value="wrong_server")):
            res_region = await flow.async_step_user({
                CONF_EMAIL: "a@b.com",
                CONF_PASSWORD: "pw",
                CONF_SERVER: SERVER_INTERNATIONAL,
            })
        self.assertEqual(res_region["errors"], {"base": "wrong_server"})

        # Valid EU selection sets lowercased unique_id and creates normalized entry
        with patch("custom_components.felicity_solar.config_flow._validate_credentials", AsyncMock(return_value=None)):
            res_ok = await flow.async_step_user({
                CONF_EMAIL: "User@Example.COM ",
                CONF_PASSWORD: "pw",
                CONF_SERVER: SERVER_EUROPE,
                CONF_CUSTOM_SERVER_URL: "   ",
            })
        flow.async_set_unique_id.assert_awaited_with("user@example.com")
        flow._abort_if_unique_id_configured.assert_called()
        self.assertEqual(res_ok["type"], "create_entry")
        self.assertEqual(res_ok["data"], {
            CONF_EMAIL: "User@Example.COM",
            CONF_PASSWORD: "pw",
            CONF_SERVER: SERVER_EUROPE,
            CONF_CUSTOM_SERVER_URL: "",
        })

        # Duplicate account aborts with already_configured
        flow._abort_if_unique_id_configured = MagicMock(side_effect=AbortFlow("already_configured"))
        with self.assertRaises(AbortFlow) as ctx:
            await flow.async_step_user({
                CONF_EMAIL: "USER@example.com",
                CONF_PASSWORD: "pw",
                CONF_SERVER: SERVER_EUROPE,
            })
        self.assertEqual(ctx.exception.reason, "already_configured")

    async def test_reauth_syncs_options_and_avoids_double_reload(self):
        entry = MagicMock()
        entry.entry_id = "entry_1"
        entry.data = {
            CONF_EMAIL: "a@b.com",
            CONF_PASSWORD: "old",
            CONF_SERVER: SERVER_INTERNATIONAL,
            CONF_CUSTOM_SERVER_URL: "https://old.example.com",
        }
        entry.options = {
            CONF_UPDATE_INTERVAL: 120,
            CONF_SERVER: SERVER_INTERNATIONAL,
            CONF_CUSTOM_SERVER_URL: "https://old.example.com",
        }

        coord = FelicitySolarCoordinator.__new__(FelicitySolarCoordinator)
        coord.api = MagicMock()
        coord.api.base_url = "https://old.example.com"
        coord.async_request_refresh = AsyncMock()

        hass = MagicMock()
        hass.data = {DOMAIN: {"entry_1": coord}}
        hass.config_entries = MagicMock()
        hass.config_entries.async_get_entry = MagicMock(return_value=entry)
        hass.config_entries.async_reload = AsyncMock()

        def _fake_update(e, data=None, options=None):
            if data is not None:
                e.data = data
            if options is not None:
                e.options = options

        hass.config_entries.async_update_entry = MagicMock(side_effect=_fake_update)

        flow = FelicitySolarConfigFlow()
        flow.hass = hass
        flow.context = {"entry_id": "entry_1"}
        flow._reauth_entry = entry

        with patch("custom_components.felicity_solar.config_flow._validate_credentials", AsyncMock(return_value=None)):
            res = await flow.async_step_reauth_confirm({
                CONF_PASSWORD: "new",
                CONF_SERVER: SERVER_EUROPE,
                CONF_CUSTOM_SERVER_URL: "",
            })

        self.assertEqual(res["type"], "abort")
        self.assertEqual(res["reason"], "reauth_successful")
        self.assertEqual(entry.data[CONF_SERVER], SERVER_EUROPE)
        self.assertEqual(entry.data[CONF_CUSTOM_SERVER_URL], "")
        self.assertEqual(entry.options[CONF_SERVER], SERVER_EUROPE)
        self.assertEqual(entry.options[CONF_CUSTOM_SERVER_URL], "")
        self.assertTrue(coord._reauth_reloading)
        hass.config_entries.async_reload.assert_awaited_once_with("entry_1")

        # Simulated update listener firing after async_update_entry must NOT trigger a second reload
        await async_update_options(hass, entry)
        self.assertFalse(coord._reauth_reloading)
        hass.config_entries.async_reload.assert_awaited_once_with("entry_1")

    async def test_options_flow_skips_validation_when_url_unchanged_and_validates_on_change(self):
        entry = MagicMock()
        entry.data = {
            CONF_EMAIL: "a@b.com",
            CONF_PASSWORD: "pw",
            CONF_SERVER: SERVER_INTERNATIONAL,
            CONF_CUSTOM_SERVER_URL: "",
        }
        entry.options = {CONF_UPDATE_INTERVAL: 120}

        handler = FelicitySolarConfigFlow.async_get_options_flow(entry)
        handler._mock_config_entry = entry
        handler.hass = MagicMock()

        # Interval-only change must NOT call _validate_credentials
        with patch("custom_components.felicity_solar.config_flow._validate_credentials", AsyncMock(return_value="cannot_connect")) as mock_val:
            res_interval = await handler.async_step_init({
                CONF_UPDATE_INTERVAL: 60,
                CONF_SERVER: SERVER_INTERNATIONAL,
                CONF_CUSTOM_SERVER_URL: "",
            })
        mock_val.assert_not_awaited()
        self.assertEqual(res_interval["type"], "create_entry")
        self.assertEqual(res_interval["data"][CONF_UPDATE_INTERVAL], 60)

        # Server change MUST validate credentials
        with patch("custom_components.felicity_solar.config_flow._validate_credentials", AsyncMock(return_value="wrong_server")) as mock_val:
            res_fail = await handler.async_step_init({
                CONF_UPDATE_INTERVAL: 60,
                CONF_SERVER: SERVER_EUROPE,
                CONF_CUSTOM_SERVER_URL: "",
            })
        mock_val.assert_awaited_once_with(handler.hass, "a@b.com", "pw", SERVER_URLS[SERVER_EUROPE], "EU")
        self.assertEqual(res_fail["type"], "form")
        self.assertEqual(res_fail["errors"], {"base": "wrong_server"})

        # Invalid custom URL rejected
        res_bad_url = await handler.async_step_init({
            CONF_UPDATE_INTERVAL: 60,
            CONF_SERVER: SERVER_EUROPE,
            CONF_CUSTOM_SERVER_URL: "https://example.com?bad=1",
        })
        self.assertEqual(res_bad_url["errors"], {"base": "invalid_server_url"})

    def test_translations_contain_server_options_and_errors(self):
        base = REPO_ROOT / "custom_components" / "felicity_solar"
        for rel in ("strings.json", "translations/en.json", "translations/fr.json"):
            with self.subTest(file=rel):
                data = json.loads((base / rel).read_text(encoding="utf-8"))
                for err in ("invalid_auth", "wrong_server", "invalid_server_url", "cannot_connect", "unknown"):
                    self.assertIn(err, data["config"]["error"])
                    self.assertIn(err, data["options"]["error"])
                self.assertIn("international", data["selector"]["server"]["options"])
                self.assertIn("europe", data["selector"]["server"]["options"])
                for step in ("user", "reauth_confirm"):
                    self.assertIn("server", data["config"]["step"][step]["data"])
                    self.assertIn("custom_server_url", data["config"]["step"][step]["data"])
                self.assertIn("server", data["options"]["step"]["init"]["data"])
                self.assertIn("custom_server_url", data["options"]["step"]["init"]["data"])


if __name__ == "__main__":
    unittest.main()
