import logging
import re
import base64
import asyncio
from urllib.parse import urljoin
from datetime import datetime
from enum import Enum
import jwt
from Crypto.PublicKey import RSA
from Crypto.Cipher import PKCS1_v1_5
import aiohttp
from homeassistant.helpers.storage import Store

from .const import DEFAULT_SERVER, DOMAIN, SERVER_URLS, resolve_node_code, resolve_openapi_base_url
from .shine_mapping import build_shine_key_map, enrich_shine_settings

_LOGGER = logging.getLogger(__name__)


class FelicityAuthError(ValueError):
    """Raised when Felicity Cloud rejects credentials or reports an inactive account."""


class FelicityServerRegionError(FelicityAuthError):
    """Raised when the Felicity Cloud server rejects login due to regional migration (code 1006062)."""


DEFAULT_RSA_PUBLIC_KEY = (
    "-----BEGIN PUBLIC KEY-----\n"
    "MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAnAJE68pjWZmtSg6ZJs9F"
    "ZugJXC6bBSluTW6mJttOLOaljrdErVnM5DNN+YFzpB9pAysTErjY1bnSVuEwQSwp"
    "tnqUji7Ch2qMj2n+0eCp8p6vtSh7/tFr2ul8nDRtkoswLANAIwtUk/G85ipMpmY1"
    "W642LImnEJmGkkddlbjbjxJTZWR5hc/d9cPWb+AR77LxFFrMik3c+44v1kQlIPFP"
    "6EjIbOvt/Lv7fHWD9JI/YzN4y1gK7C/VQdNGuikQyNg+5W3rg9ecYf9I5uLAQwY/"
    "hxeI3lbNsErebqKe2EbJ8AwcNIC0lDBz53Sq0ML89QapEuy3fB+upuctxLULVDCb"
    "NwIDAQAB\n"
    "-----END PUBLIC KEY-----"
)

OPENAPI_RSA_PUBLIC_KEY = (
    "-----BEGIN PUBLIC KEY-----\n"
    "MFwwDQYJKoZIhvcNAQEBBQADSwAwSAJBAK0GDivaRzIKeTmQnAxAYh2LChuHWDp0"
    "yHZ0zIvm+Eoi7J+rx7phqR7EtkBDO3HWqAXVkNDeeQaU32P5w1Q4FVUCAwEAAQ==\n"
    "-----END PUBLIC KEY-----"
)


DEFAULT_HTTP_TIMEOUT_SECONDS = 30
MAX_DEVICE_LIST_PAGES = 50
DEFAULT_DEVICE_LIST_PAGE_SIZE = 50
MAX_OPENAPI_PAGE_SIZE = 300


STORAGE_VERSION = 1

FORBIDDEN_SETTING_KEYS: frozenset[str] = frozenset(
    {
        "factoryreset",
        "cleareventlog",
        "clearenergystoragelog",
        "cleararcfault",
        "faultclearanceandrestart",
    }
)

REQUIRED_SHINE_META_KEYS: tuple[str, ...] = (
    "groupId",
    "paramType",
    "useType",
    "dataHandlerType",
)


def is_forbidden_setting_key(key: str) -> bool:
    """Return True if a setting parameter key is a destructive reset/clear command."""
    normalized = re.sub(r"[^a-z0-9]", "", str(key).lower())
    return normalized in FORBIDDEN_SETTING_KEYS


def get_token_store(hass, entry_id: str) -> Store:
    """Return a per-entry Home Assistant Store for Felicity Solar tokens."""
    return Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}.tokens")


class DeviceTypeEnum(str, Enum):
    LITHIUM_BATTERY_PACK = "LITHIUM_BATTERY_PACK"
    HIGH_FREQUENCY_INVERTER = "HIGH_FREQUENCY_INVERTER"
    LOW_FREQUENCY_INVERTER = "LOW_FREQUENCY_INVERTER"
    HYBRID_INVERTER = "HYBRID_INVERTER"
    ENERGY_STORAGE_INVERTER = "ENERGY_STORAGE_INVERTER"
    TREX_INVERTER = "TREX_INVERTER"
    SINGLE_PHASE_HYBRID_INVERTER = "SINGLE_PHASE_HYBRID_INVERTER"


class FelicitySolarAPI:
    LOGIN_URL = "https://shine.felicitysolar.com/login"
    API_URL_DEVICE_LIST = "https://shine-api.felicitysolar.com/device/list_device_all_type"
    API_URL_DEVICE_SNAPSHOT = "https://shine-api.felicitysolar.com/device/get_device_snapshot"
    API_URL_SHINE_SETTINGS = "https://shine-api.felicitysolar.com/deviceCommand/get_command_setting_original_value"
    API_URL_SHINE_SETTING_CONFIG = "https://shine-api.felicitysolar.com/deviceCommand/get_command_product_setting_config"
    API_URL_SHINE_SET_COMMAND = "https://shine-api.felicitysolar.com/deviceCommand/create_setting_command"
    API_URL_SHINE_READ_DEVICE = "https://shine-api.felicitysolar.com/deviceCommand/read_data_form_device"
    API_URL_SHINE_COMMAND_STATUS = "https://shine-api.felicitysolar.com/deviceCommand/get_device_command_status"
    API_URL_USER_LOGIN = "https://shine-api.felicitysolar.com/userlogin"
    API_URL_OPENAPI_LOGIN = "https://open-api.felicitysolar.com/openApi/sec/login"
    API_URL_REFRESH_TOKEN = "https://open-api.felicitysolar.com/openApi/sec/refreshToken"
    API_URL_USER_INFO = "https://open-api.felicitysolar.com/openApi/sec/userInfo"
    API_URL_DEVICE_BASIC = "https://open-api.felicitysolar.com/openApi/data/deviceDataBasic/"
    API_URL_DEVICE_WARN = "https://open-api.felicitysolar.com/openApi/data/deviceDataWarn/"
    API_URL_DEVICE_SETTING = "https://open-api.felicitysolar.com/openApi/cmd/deviceSetting"
    API_URL_DEVICE_SETTING_QUERY = "https://open-api.felicitysolar.com/openApi/cmd/deviceSetting/"
    API_URL_DEVICE_SETTING_PARAMS = "https://open-api.felicitysolar.com/openApi/cmd/deviceSetting/params"
    API_URL_DEVICE_ENERGY = "https://open-api.felicitysolar.com/openApi/data/deviceDataEnergy"
    API_URL_DEVICE_HISTORY = "https://open-api.felicitysolar.com/openApi/data/deviceDataHistory/"
    API_URL_DEVICE_POWER = "https://open-api.felicitysolar.com/openApi/data/devicePowerData/"
    API_URL_PLANTS_LIST = "https://open-api.felicitysolar.com/openApi/plants/list"
    API_URL_PLANT_POWER = "https://open-api.felicitysolar.com/openApi/data/plantPowerData/"
    API_URL_PLANT_ENERGY = "https://open-api.felicitysolar.com/openApi/data/plantDataEnergy"

    def __init__(
        self,
        email: str,
        password: str,
        session: aiohttp.ClientSession,
        base_url: str | None = None,
        node_code: str | None = None,
        store: Store | None = None,
    ):
        self.email = email
        self.password = password
        self.session = session
        self._store = store

        resolved_base = (base_url or SERVER_URLS[DEFAULT_SERVER]).strip().rstrip("/")
        self.base_url: str = resolved_base
        self.node_code: str = node_code or resolve_node_code(base_url=resolved_base)
        self.openapi_base_url: str = resolve_openapi_base_url(resolved_base, self.node_code)
        openapi_base = self.openapi_base_url

        self.API_URL_DEVICE_LIST = f"{resolved_base}/device/list_device_all_type"
        self.API_URL_DEVICE_SNAPSHOT = f"{resolved_base}/device/get_device_snapshot"
        self.API_URL_SHINE_SETTINGS = f"{resolved_base}/deviceCommand/get_command_setting_original_value"
        self.API_URL_SHINE_SETTING_CONFIG = f"{resolved_base}/deviceCommand/get_command_product_setting_config"
        self.API_URL_SHINE_SET_COMMAND = f"{resolved_base}/deviceCommand/create_setting_command"
        self.API_URL_SHINE_READ_DEVICE = f"{resolved_base}/deviceCommand/read_data_form_device"
        self.API_URL_SHINE_COMMAND_STATUS = f"{resolved_base}/deviceCommand/get_device_command_status"
        self.API_URL_USER_LOGIN = f"{resolved_base}/userlogin"
        self.API_URL_OPENAPI_LOGIN = f"{openapi_base}/openApi/sec/login"
        self.API_URL_REFRESH_TOKEN = f"{openapi_base}/openApi/sec/refreshToken"
        self.API_URL_USER_INFO = f"{openapi_base}/openApi/sec/userInfo"
        self.API_URL_DEVICE_BASIC = f"{openapi_base}/openApi/data/deviceDataBasic/"
        self.API_URL_DEVICE_WARN = f"{openapi_base}/openApi/data/deviceDataWarn/"
        self.API_URL_DEVICE_SETTING = f"{openapi_base}/openApi/cmd/deviceSetting"
        self.API_URL_DEVICE_SETTING_QUERY = f"{openapi_base}/openApi/cmd/deviceSetting/"
        self.API_URL_DEVICE_SETTING_PARAMS = f"{openapi_base}/openApi/cmd/deviceSetting/params"
        self.API_URL_DEVICE_ENERGY = f"{openapi_base}/openApi/data/deviceDataEnergy"
        self.API_URL_DEVICE_HISTORY = f"{openapi_base}/openApi/data/deviceDataHistory/"
        self.API_URL_DEVICE_POWER = f"{openapi_base}/openApi/data/devicePowerData/"
        self.API_URL_PLANTS_LIST = f"{openapi_base}/openApi/plants/list"
        self.API_URL_PLANT_POWER = f"{openapi_base}/openApi/data/plantPowerData/"
        self.API_URL_PLANT_ENERGY = f"{openapi_base}/openApi/data/plantDataEnergy"

        self.bearer_token: str | None = None
        self.token_expiration: datetime | None = None
        self.refresh_token: str | None = None
        self.openapi_bearer_token: str | None = None
        self.openapi_token_expiration: datetime | None = None
        self.openapi_refresh_token: str | None = None
        self.devices_serial_numbers: list[str] = []
        self.has_openapi_permissions: bool | None = None
        self.has_shine_control: bool | None = None
        self._auth_lock = asyncio.Lock()
        self._openapi_auth_lock = asyncio.Lock()
        self._setting_params_cache: dict[tuple[str, str], list[dict]] = {}
        self._shine_setting_config_cache: dict[str, dict[str, dict]] = {}
        self._shine_key_map: dict[str, dict[str, str]] = {}
        self._shine_key_scales: dict[str, dict[str, float]] = {}
        self._shine_setting_params_cache: dict[str, list[dict]] = {}
        self._shine_live_synced: set[str] = set()
        self._unsupported_optional_endpoints: set[str] = set()

    async def initialize(self) -> None:
        _LOGGER.info("Initializing Felicity Solar API for %s", self.email)
        await self._load_token_cache()
        await self._ensure_authenticated()
        await self._load_devices_serial_numbers()
        _LOGGER.info(
            "Initialization complete, found %d device(s): %s",
            len(self.devices_serial_numbers),
            self.devices_serial_numbers
        )

    async def refresh_devices(self) -> None:
        _LOGGER.info("Refreshing device list for %s", self.email)
        await self._ensure_authenticated()
        await self._load_devices_serial_numbers()
        _LOGGER.info("Device refresh complete, %d device(s) found", len(self.devices_serial_numbers))

    def get_devices_serial_numbers(self) -> list[str]:
        return self.devices_serial_numbers

    async def _ensure_authenticated(self) -> None:
        if self._is_logged_in():
            return
        async with self._auth_lock:
            if not self._is_logged_in():
                refreshed = await self._refresh_token()
                if not refreshed:
                    await self._login()

    async def _reauthenticate(self, failed_token: str | None = None) -> None:
        """Serialize forced re-authentication on expired/invalid token codes (998/999)."""
        async with self._auth_lock:
            if failed_token and self.bearer_token != failed_token and self._is_logged_in():
                return
            await self._login()

    def _mark_optional_endpoint_unsupported(self, endpoint_key: str) -> None:
        """Silence a single optional/in-development OpenAPI endpoint on 2001528 without disabling global OpenAPI."""
        if endpoint_key not in self._unsupported_optional_endpoints:
            self._unsupported_optional_endpoints.add(endpoint_key)
            _LOGGER.info(
                "Optional OpenAPI endpoint '%s' returned code 2001528 for %s; skipping future calls to this endpoint only.",
                endpoint_key,
                self.email,
            )

    def _is_openapi_logged_in(self) -> bool:
        if not self.openapi_bearer_token or not self.openapi_token_expiration:
            return False
        return self.openapi_token_expiration > datetime.now()

    def _encrypt_openapi_password(self, password: str) -> str:
        key = RSA.import_key(OPENAPI_RSA_PUBLIC_KEY)
        cipher = PKCS1_v1_5.new(key)
        encrypted = cipher.encrypt(password.encode("utf-8"))
        return base64.b64encode(encrypted).decode("utf-8")

    async def _refresh_openapi_token(self) -> bool:
        if not self.openapi_refresh_token:
            return False
        headers = {
            "accept": "application/json, text/plain, */*",
            "content-type": "application/json",
            "Node": self.node_code,
        }
        payload = {"refreshToken": self.openapi_refresh_token}
        try:
            async with self.session.post(self.API_URL_REFRESH_TOKEN, headers=headers, json=payload) as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get("code") in (200, 0) and isinstance(data.get("data"), dict):
                        token_data = data["data"]
                        new_token = token_data.get("token")
                        if new_token:
                            clean_token = new_token.replace("Bearer_", "")
                            decrypted = jwt.decode(clean_token, options={"verify_signature": False})
                            self.openapi_token_expiration = datetime.fromtimestamp(decrypted["exp"])
                            self.openapi_bearer_token = new_token
                            if token_data.get("refreshToken"):
                                self.openapi_refresh_token = token_data["refreshToken"]
                            self.has_openapi_permissions = True
                            return True
        except Exception as err:
            _LOGGER.debug("OpenAPI token refresh failed for %s: %s", self.email, err)
        return False

    async def _login_openapi(self) -> bool:
        """Authenticate against POST /openApi/sec/login using the OpenAPI RSA public key."""
        try:
            password_hash = self._encrypt_openapi_password(self.password)
        except Exception as err:
            _LOGGER.warning("Failed to encrypt password for OpenAPI login: %s", err)
            return False

        headers = {
            "accept": "application/json, text/plain, */*",
            "content-type": "application/json",
            "Node": self.node_code,
        }
        payload = {
            "userName": self.email,
            "password": password_hash,
        }
        try:
            async with self.session.post(self.API_URL_OPENAPI_LOGIN, headers=headers, json=payload) as response:
                if response.status == 200:
                    data = await response.json()
                    code = data.get("code")
                    if code in (200, 0) and isinstance(data.get("data"), dict):
                        token_data = data["data"]
                        token = token_data.get("token")
                        if token:
                            clean_token = token.replace("Bearer_", "")
                            decrypted = jwt.decode(clean_token, options={"verify_signature": False})
                            self.openapi_token_expiration = datetime.fromtimestamp(decrypted["exp"])
                            self.openapi_bearer_token = token
                            if token_data.get("refreshToken"):
                                self.openapi_refresh_token = token_data["refreshToken"]
                            self.has_openapi_permissions = True
                            _LOGGER.info(
                                "OpenAPI login successful for %s on %s",
                                self.email,
                                self.openapi_base_url,
                            )
                            return True
                    if code in (2001528, 1002006, 1002001):
                        self._handle_permission_denied(self.email, f"openapi login (code {code})")
                        return False
                    _LOGGER.warning(
                        "OpenAPI login returned code %s for %s: %s",
                        code,
                        self.email,
                        data.get("message"),
                    )
                elif response.status in (401, 403):
                    self._handle_permission_denied(self.email, f"openapi login (HTTP {response.status})")
                    return False
                else:
                    body = await response.text()
                    _LOGGER.warning("OpenAPI login returned HTTP %s for %s: %s", response.status, self.email, body)
        except Exception as err:
            _LOGGER.warning("OpenAPI login failed for %s: %s", self.email, err)
        return False

    async def _ensure_openapi_authenticated(self) -> bool:
        """Ensure an OpenAPI JWT is obtained via POST /openApi/sec/login when available."""
        if self.has_openapi_permissions is False:
            return False
        await self._ensure_authenticated()
        if self._is_openapi_logged_in():
            return True
        async with self._openapi_auth_lock:
            if self.has_openapi_permissions is False:
                return False
            if self._is_openapi_logged_in():
                return True
            if await self._refresh_openapi_token():
                return True
            await self._login_openapi()
        return self.has_openapi_permissions is not False

    async def _reauthenticate_openapi(self, failed_token: str | None = None) -> None:
        """Re-authenticate OpenAPI token (and fall back to Shine _reauthenticate if OpenAPI token wasn't used)."""
        if self.openapi_bearer_token:
            async with self._openapi_auth_lock:
                if failed_token and self.openapi_bearer_token != failed_token and self._is_openapi_logged_in():
                    return
                if await self._login_openapi():
                    return
        await self._reauthenticate(failed_token)

    def _openapi_headers(self, content_type: str | None = None) -> dict[str, str]:
        headers = {
            "Accept": "application/json, text/plain, */*",
            "Authorization": self.openapi_bearer_token or self.bearer_token,
            "Lang": "en_US",
            "Node": self.node_code,
        }
        if content_type:
            headers["Content-Type"] = content_type
        return headers

    def _handle_permission_denied(self, device_sn: str, endpoint_name: str) -> None:
        """Handle 2001528 permission denied response and silence future OpenAPI calls."""
        if self.has_openapi_permissions is not False:
            self.has_openapi_permissions = False
            _LOGGER.warning(
                "Felicity Cloud account %s does not have OpenAPI privileges (code 2001528). "
                "Standard telemetry is 100%% functional, but remote controls and OpenAPI endpoints are disabled.",
                self.email,
            )

    async def get_device_basic_info(self, device_sn: str, _retried: bool = False) -> dict:
        """Fetch basic device info (firmware version, collector SN, status, type/subType) from OpenAPI."""
        if not await self._ensure_openapi_authenticated():
            return {}
        used_token = self.openapi_bearer_token or self.bearer_token

        _LOGGER.debug("Fetching basic device info for %s", device_sn)
        headers = self._openapi_headers()
        url = f"{self.API_URL_DEVICE_BASIC}{device_sn}"

        try:
            async with self.session.get(url, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    code = data.get("code")
                    if code in (200, 0) and "data" in data and isinstance(data["data"], dict):
                        _LOGGER.debug("Basic info retrieved for %s: %s", device_sn, data["data"])
                        return data["data"]
                    elif code in (999, 998):
                        if not _retried:
                            _LOGGER.warning("Token expired during basic info fetch for %s, re-authenticating", device_sn)
                            await self._reauthenticate_openapi(used_token)
                            return await self.get_device_basic_info(device_sn, _retried=True)
                        _LOGGER.warning("Basic info fetch for %s still returned code %s after retry", device_sn, code)
                    elif code == 2001528:
                        self._handle_permission_denied(device_sn, "basic info")
                        return {}
                    else:
                        _LOGGER.warning("Basic info query returned code %s for %s: %s", code, device_sn, data.get("message"))
                elif response.status in (401, 403):
                    if not _retried and await self._login_openapi():
                        return await self.get_device_basic_info(device_sn, _retried=True)
                    self._handle_permission_denied(device_sn, f"basic info (HTTP {response.status})")
                    return {}
                else:
                    body = await response.text()
                    _LOGGER.warning("Basic info query for %s returned HTTP %s: %s", device_sn, response.status, body)
        except FelicityAuthError:
            raise
        except Exception as err:
            _LOGGER.warning("Failed to fetch basic info for device %s: %s", device_sn, err)
        return {}

    async def get_device_warnings(
        self,
        device_sn: str,
        state: str | None = "0",
        start_time: str | None = None,
        end_time: str | None = None,
        _retried: bool = False,
    ) -> list[dict]:
        """Fetch alarms and warnings for a device from OpenAPI (defaulting to active/unprocessed state='0')."""
        if not await self._ensure_openapi_authenticated():
            return []
        used_token = self.openapi_bearer_token or self.bearer_token

        _LOGGER.debug("Fetching warnings for device %s (state=%s)", device_sn, state)
        headers = self._openapi_headers()
        url = f"{self.API_URL_DEVICE_WARN}{device_sn}"
        params: dict[str, str] = {}
        if state is not None and state != "":
            params["state"] = str(state)
        if start_time and end_time:
            params["startTime"] = start_time
            params["endTime"] = end_time

        try:
            req_kwargs: dict = {"headers": headers}
            if params:
                req_kwargs["params"] = params
            async with self.session.get(url, **req_kwargs) as response:
                if response.status == 200:
                    data = await response.json()
                    code = data.get("code")
                    if code in (200, 0) and "data" in data:
                        raw_warns = data["data"]
                        if isinstance(raw_warns, list):
                            return raw_warns
                        elif isinstance(raw_warns, dict):
                            return [raw_warns]
                    elif code in (999, 998):
                        if not _retried:
                            _LOGGER.warning("Token expired during warning fetch for %s, re-authenticating", device_sn)
                            await self._reauthenticate_openapi(used_token)
                            return await self.get_device_warnings(
                                device_sn,
                                state=state,
                                start_time=start_time,
                                end_time=end_time,
                                _retried=True,
                            )
                        _LOGGER.warning("Warning fetch for %s still returned code %s after retry", device_sn, code)
                    elif code == 2001528:
                        self._handle_permission_denied(device_sn, "warnings")
                        return []
                    else:
                        _LOGGER.warning("Warning query returned code %s for %s: %s", code, device_sn, data.get("message"))
                elif response.status in (401, 403):
                    if not _retried and await self._login_openapi():
                        return await self.get_device_warnings(
                            device_sn,
                            state=state,
                            start_time=start_time,
                            end_time=end_time,
                            _retried=True,
                        )
                    self._handle_permission_denied(device_sn, f"warnings (HTTP {response.status})")
                    return []
                else:
                    body = await response.text()
                    _LOGGER.warning("Warning query for %s returned HTTP %s: %s", device_sn, response.status, body)
        except FelicityAuthError:
            raise
        except Exception as err:
            _LOGGER.warning("Failed to fetch warnings for device %s: %s", device_sn, err)
        return []

    def _shine_headers(self) -> dict[str, str]:
        return {
            "accept": "application/json, text/plain, */*",
            "authorization": self.bearer_token,
            "content-type": "application/json",
            "lang": "en_US",
            "Node": self.node_code,
        }

    async def get_shine_setting_config(self, device_sn: str, _retried: bool = False) -> dict[str, dict]:
        """Fetch and decode Shine portal product setting metadata (groupId, paramType, useType, etc.)."""
        if device_sn in self._shine_setting_config_cache:
            return self._shine_setting_config_cache[device_sn]
        await self._ensure_authenticated()
        used_token = self.bearer_token
        payload = {"deviceSn": device_sn, "oldVersion": 1}
        try:
            async with self.session.post(
                self.API_URL_SHINE_SETTING_CONFIG, headers=self._shine_headers(), json=payload
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    code = data.get("code")
                    if code in (200, 0) and isinstance(data.get("data"), dict):
                        raw_data = data["data"]
                        comp_list = raw_data.get("compressMetadataList") or []
                        mapping = raw_data.get("mapping") or {}
                        decoded: dict[str, dict] = {}
                        if isinstance(comp_list, list) and isinstance(mapping, dict):
                            for item in comp_list:
                                if not isinstance(item, dict):
                                    continue
                                expanded = {
                                    long_k: item[short_k]
                                    for long_k, short_k in mapping.items()
                                    if short_k in item
                                }
                                fname = expanded.get("fieldName")
                                if fname:
                                    decoded[str(fname)] = expanded
                        self._shine_setting_config_cache[device_sn] = decoded
                        return decoded
                    elif code in (999, 998) and not _retried:
                        await self._reauthenticate(used_token)
                        return await self.get_shine_setting_config(device_sn, _retried=True)
        except FelicityAuthError:
            raise
        except Exception as err:
            _LOGGER.debug("Failed to fetch Shine setting config for %s: %s", device_sn, err)
        return {}

    async def _sync_shine_device_settings_live(
        self,
        device_sn: str,
        timeout_seconds: float = 12.0,
        poll_interval: float = 1.5,
    ) -> bool:
        """Trigger a live read from the inverter on Shine portal so cloud settings are up to date."""
        await self._ensure_authenticated()
        payload = {"deviceSn": device_sn, "operation": 2}
        cmd_id = None
        try:
            async with self.session.post(
                self.API_URL_SHINE_READ_DEVICE, headers=self._shine_headers(), json=payload
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get("code") in (200, 0) and isinstance(data.get("data"), dict):
                        cmd_id = data["data"].get("id")
        except FelicityAuthError:
            raise
        except Exception as err:
            _LOGGER.debug("Shine live read trigger failed for %s: %s", device_sn, err)
            return False

        if not cmd_id:
            return False

        _LOGGER.info("Triggered live Shine settings read for %s (command id=%s)", device_sn, cmd_id)
        deadline = asyncio.get_running_loop().time() + timeout_seconds
        while asyncio.get_running_loop().time() < deadline:
            await asyncio.sleep(poll_interval)
            try:
                async with self.session.post(
                    self.API_URL_SHINE_COMMAND_STATUS,
                    headers=self._shine_headers(),
                    json={"id": str(cmd_id)},
                ) as status_resp:
                    if status_resp.status == 200:
                        status_data = await status_resp.json()
                        if status_data.get("code") in (200, 0) and isinstance(status_data.get("data"), dict):
                            res = status_data["data"].get("result")
                            if res is not None:
                                if str(res) == "1":
                                    _LOGGER.info("Live Shine settings read completed for %s", device_sn)
                                    return True
                                _LOGGER.debug("Live Shine settings read for %s finished with result=%s", device_sn, res)
                                return False
            except FelicityAuthError:
                raise
            except Exception as err:
                _LOGGER.debug("Shine command status poll error for %s: %s", device_sn, err)
                return False

        _LOGGER.debug("Live Shine settings read timed out after %.1fs for %s; using cached cloud values", timeout_seconds, device_sn)
        return False

    async def get_shine_device_settings(self, device_sn: str, _retried: bool = False) -> dict:
        """Fetch current inverter settings via Shine portal endpoint (works without OpenAPI privileges)."""
        await self._ensure_authenticated()
        if device_sn not in self._shine_live_synced:
            self._shine_live_synced.add(device_sn)
            await self._sync_shine_device_settings_live(device_sn)
        used_token = self.bearer_token
        payload = {"deviceSn": device_sn, "oldVersion": 1}
        try:
            async with self.session.post(
                self.API_URL_SHINE_SETTINGS, headers=self._shine_headers(), json=payload
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    code = data.get("code")
                    if code in (200, 0) and isinstance(data.get("data"), dict) and data["data"]:
                        self.has_shine_control = True
                        raw_settings = data["data"]
                        shine_config = await self.get_shine_setting_config(device_sn)
                        openapi_to_shine, synthesized_params = build_shine_key_map(raw_settings, shine_config)
                        self._shine_key_map[device_sn] = openapi_to_shine
                        self._shine_setting_params_cache[device_sn] = synthesized_params
                        enriched, scales = enrich_shine_settings(raw_settings, openapi_to_shine)
                        self._shine_key_scales[device_sn] = scales
                        _LOGGER.info(
                            "Settings retrieved via Shine portal for %s (%d raw, %d mapped to OpenAPI keys)",
                            device_sn,
                            len(raw_settings),
                            len(openapi_to_shine),
                        )
                        return enriched
                    elif code in (999, 998) and not _retried:
                        await self._reauthenticate(used_token)
                        return await self.get_shine_device_settings(device_sn, _retried=True)
                    else:
                        _LOGGER.debug(
                            "Shine settings query returned code %s for %s: %s",
                            code,
                            device_sn,
                            data.get("message"),
                        )
        except FelicityAuthError:
            raise
        except Exception as err:
            _LOGGER.debug("Failed to fetch Shine settings for %s: %s", device_sn, err)
        return {}

    async def set_shine_device_setting(self, device_sn: str, content: dict, _retried: bool = False) -> bool:
        """Send inverter setting command via Shine portal endpoint (works without OpenAPI privileges)."""
        if not isinstance(content, dict) or not content:
            _LOGGER.warning("Refusing Shine portal write for %s: content must be a non-empty dict", device_sn)
            return False

        await self._ensure_authenticated()
        used_token = self.bearer_token
        config_map = await self.get_shine_setting_config(device_sn)
        key_map = self._shine_key_map.get(device_sn, {})
        scale_map = self._shine_key_scales.get(device_sn, {})

        device_commands = []
        real_params = []
        for field_name, field_value in content.items():
            if is_forbidden_setting_key(field_name):
                _LOGGER.warning("Refusing forbidden setting key '%s' for device %s", field_name, device_sn)
                return False
            if str(field_name).lower().startswith("ecorule") or isinstance(field_value, (dict, list)):
                _LOGGER.warning(
                    "Refusing Shine portal write for %s: '%s' (ECO rule / structured payload) is not supported over the Shine portal fallback",
                    device_sn,
                    field_name,
                )
                return False

            shine_field = key_map.get(field_name, field_name)
            meta = config_map.get(shine_field)
            if not isinstance(meta, dict) or not all(meta.get(k) is not None for k in REQUIRED_SHINE_META_KEYS):
                _LOGGER.warning(
                    "Refusing Shine portal write for %s: missing portal metadata for '%s' (mapped '%s')",
                    device_sn,
                    field_name,
                    shine_field,
                )
                return False

            wire_value = field_value
            scale = scale_map.get(field_name)
            if scale and wire_value is not None:
                try:
                    wire_value = int(round(float(wire_value) * scale))
                except (ValueError, TypeError):
                    pass
            device_commands.append(
                {
                    "groupId": meta["groupId"],
                    "paramType": meta["paramType"],
                    "useType": meta["useType"],
                    "fieldName": shine_field,
                    "dataHandlerType": meta["dataHandlerType"],
                    "fieldValue": wire_value,
                }
            )
            real_params.append(shine_field)

        payload = {
            "deviceSn": device_sn,
            "timeZone": "UTC",
            "timestamp": int(datetime.now().timestamp() * 1000),
            "oldVersion": 1,
            "version": "1.0",
            "deviceCommands": device_commands,
            "realContentParam": real_params,
        }
        try:
            async with self.session.post(
                self.API_URL_SHINE_SET_COMMAND, headers=self._shine_headers(), json=payload
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    code = data.get("code")
                    if code in (200, 0):
                        _LOGGER.info("Shine setting command succeeded for %s: %s", device_sn, content)
                        return True
                    elif code in (999, 998) and not _retried:
                        await self._reauthenticate(used_token)
                        return await self.set_shine_device_setting(device_sn, content, _retried=True)
                    else:
                        _LOGGER.error(
                            "Shine setting command failed for %s (code %s): %s",
                            device_sn,
                            code,
                            data.get("message"),
                        )
                else:
                    _LOGGER.error("HTTP error %s when sending Shine setting command to %s", response.status, device_sn)
        except FelicityAuthError:
            raise
        except Exception as err:
            _LOGGER.error("Exception when sending Shine setting command to %s: %s", device_sn, err)
        return False

    async def get_device_settings(self, device_sn: str, _retried: bool = False) -> dict:
        """Fetch remote control settings for an inverter device (OpenAPI first, Shine portal fallback)."""
        if not await self._ensure_openapi_authenticated():
            return await self.get_shine_device_settings(device_sn)
        used_token = self.openapi_bearer_token or self.bearer_token

        _LOGGER.info("Fetching remote settings for inverter %s", device_sn)
        headers = self._openapi_headers()
        url = f"{self.API_URL_DEVICE_SETTING_QUERY}{device_sn}"
        params = {"deviceSn": device_sn}

        try:
            async with self.session.get(url, headers=headers, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    code = data.get("code")
                    if code in (200, 0) and "data" in data and isinstance(data["data"], dict) and data["data"]:
                        _LOGGER.info("Settings successfully retrieved for %s (%d parameter(s))", device_sn, len(data["data"]))
                        self.has_openapi_permissions = True
                        return data["data"]
                    elif code in (999, 998):
                        if not _retried:
                            _LOGGER.warning("Token expired during settings fetch for %s, re-authenticating", device_sn)
                            await self._reauthenticate_openapi(used_token)
                            return await self.get_device_settings(device_sn, _retried=True)
                        _LOGGER.warning("Settings fetch for %s still returned code %s after retry", device_sn, code)
                    elif code == 2001528:
                        self._handle_permission_denied(device_sn, "settings")
                        return await self.get_shine_device_settings(device_sn)
                    elif code == 1006051:
                        _LOGGER.warning(
                            "Settings query for %s failed with code 1006051 (Failed to send command): "
                            "Inverter or datalogger is unreachable or did not respond in time.",
                            device_sn
                        )
                    else:
                        _LOGGER.warning(
                            "Settings query returned code %s for %s: %s (data: %s)",
                            code, device_sn, data.get("message"), data.get("data")
                        )
                elif response.status in (401, 403):
                    if not _retried and await self._login_openapi():
                        return await self.get_device_settings(device_sn, _retried=True)
                    self._handle_permission_denied(device_sn, f"settings (HTTP {response.status})")
                    return await self.get_shine_device_settings(device_sn)
                elif response.status == 404:
                    # Fallback attempt without path variable, using query parameter only
                    alt_url = self.API_URL_DEVICE_SETTING
                    _LOGGER.info("Path endpoint returned 404, attempting fallback to %s for %s", alt_url, device_sn)
                    async with self.session.get(alt_url, headers=headers, params=params) as alt_resp:
                        if alt_resp.status == 200:
                            alt_data = await alt_resp.json()
                            alt_code = alt_data.get("code")
                            if alt_code in (200, 0) and "data" in alt_data and isinstance(alt_data["data"], dict) and alt_data["data"]:
                                _LOGGER.info("Settings retrieved via fallback query for %s (%d parameter(s))", device_sn, len(alt_data["data"]))
                                self.has_openapi_permissions = True
                                return alt_data["data"]
                            elif alt_code == 2001528:
                                self._handle_permission_denied(device_sn, "fallback settings")
                                return await self.get_shine_device_settings(device_sn)
                            else:
                                _LOGGER.warning("Fallback settings query returned code %s for %s: %s", alt_code, device_sn, alt_data.get("message"))
                        else:
                            alt_body = await alt_resp.text()
                            _LOGGER.warning("Fallback settings query returned HTTP %s for %s: %s", alt_resp.status, device_sn, alt_body)
                else:
                    body = await response.text()
                    _LOGGER.warning("Settings query for %s returned HTTP %s: %s", device_sn, response.status, body)
        except FelicityAuthError:
            raise
        except Exception as err:
            _LOGGER.warning("Failed to fetch settings for device %s: %s", device_sn, err)
        return {}

    async def get_device_setting_params(
        self,
        type_code: str,
        sub_type_code: str,
        _retried: bool = False,
    ) -> list[dict]:
        """Fetch supported remote control setting schema/ranges for a device model from OpenAPI."""
        if (
            self.has_openapi_permissions is False
            or "setting_params" in self._unsupported_optional_endpoints
            or not type_code
        ):
            return []
        cache_key = (str(type_code), str(sub_type_code or ""))
        if cache_key in self._setting_params_cache:
            return self._setting_params_cache[cache_key]

        if not await self._ensure_openapi_authenticated():
            return []
        used_token = self.openapi_bearer_token or self.bearer_token
        headers = self._openapi_headers()
        params = {"typeCode": cache_key[0], "subTypeCode": cache_key[1]}

        try:
            async with self.session.get(self.API_URL_DEVICE_SETTING_PARAMS, headers=headers, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    code = data.get("code")
                    if code in (200, 0) and isinstance(data.get("data"), list):
                        self._setting_params_cache[cache_key] = data["data"]
                        return data["data"]
                    elif code in (999, 998):
                        if not _retried:
                            _LOGGER.warning("Token expired during setting params fetch, re-authenticating")
                            await self._reauthenticate_openapi(used_token)
                            return await self.get_device_setting_params(type_code, sub_type_code, _retried=True)
                    elif code == 2001528:
                        self._mark_optional_endpoint_unsupported("setting_params")
                        return []
                    else:
                        _LOGGER.debug("Setting params query returned code %s for %s: %s", code, cache_key, data.get("message"))
                elif response.status in (401, 403):
                    self._mark_optional_endpoint_unsupported("setting_params")
                    return []
        except FelicityAuthError:
            raise
        except Exception as err:
            _LOGGER.warning("Failed to fetch setting params for %s: %s", cache_key, err)
        return []

    async def set_device_setting(self, device_sn: str, content: dict, _retried: bool = False) -> bool:
        """Send remote control settings for an inverter device (OpenAPI first, Shine portal fallback)."""
        if not isinstance(content, dict) or not content:
            _LOGGER.warning("Refusing setting command for device %s: content must be a non-empty dict", device_sn)
            return False
        for key in content:
            if is_forbidden_setting_key(key):
                _LOGGER.warning("Refusing forbidden setting key '%s' for device %s", key, device_sn)
                return False

        if not await self._ensure_openapi_authenticated():
            if self.has_shine_control:
                return await self.set_shine_device_setting(device_sn, content)
            _LOGGER.error("Cannot set parameter on device %s: account %s lacks OpenAPI permissions (code 2001528)", device_sn, self.email)
            return False
        used_token = self.openapi_bearer_token or self.bearer_token

        _LOGGER.info("Sending setting command for device %s: %s", device_sn, content)
        headers = {
            "accept": "application/json, text/plain, */*",
            "authorization": used_token,
            "content-type": "application/json",
            "lang": "en_US",
            "Node": self.node_code,
        }
        payload = {
            "deviceSn": device_sn,
            "content": content,
        }

        try:
            async with self.session.post(self.API_URL_DEVICE_SETTING, headers=headers, json=payload) as response:
                if response.status == 200:
                    data = await response.json()
                    code = data.get("code")
                    if code in (200, 0):
                        _LOGGER.info("Setting command succeeded for %s: %s", device_sn, data.get("data"))
                        return True
                    elif code in (999, 998):
                        if not _retried:
                            _LOGGER.warning("Token expired during setting command for %s, re-authenticating", device_sn)
                            await self._reauthenticate_openapi(used_token)
                            return await self.set_device_setting(device_sn, content, _retried=True)
                        _LOGGER.error("Setting command for %s still returned code %s after retry", device_sn, code)
                    elif code == 1006051:
                        _LOGGER.error("Failed to send command to device %s (code 1006051) — device may be offline or unreachable", device_sn)
                    elif code == 2001528:
                        self._handle_permission_denied(device_sn, "set device setting")
                        return False
                    else:
                        _LOGGER.error("Setting command failed for %s (code %s): %s", device_sn, code, data.get("message"))
                elif response.status in (401, 403):
                    if not _retried and await self._login_openapi():
                        return await self.set_device_setting(device_sn, content, _retried=True)
                    self._handle_permission_denied(device_sn, f"set device setting (HTTP {response.status})")
                    return False
                else:
                    _LOGGER.error("HTTP error %s when setting parameters on %s", response.status, device_sn)
        except FelicityAuthError:
            raise
        except Exception as err:
            _LOGGER.error("Exception when sending setting command to device %s: %s", device_sn, err)
        return False

    async def get_device_energy_data(
        self,
        device_sn: str,
        time_dimension: str = "day",
        date_str: str | None = None,
        page_num: int = 1,
        page_size: int = 10,
        _retried: bool = False,
    ) -> dict:
        """Fetch historical aggregated energy data (day/month/year/total) from OpenAPI."""
        if not await self._ensure_openapi_authenticated():
            return {}
        used_token = self.openapi_bearer_token or self.bearer_token

        clamped_size = max(1, min(int(page_size), MAX_OPENAPI_PAGE_SIZE))
        _LOGGER.debug("Fetching energy data for device %s (dim=%s)", device_sn, time_dimension)
        headers = self._openapi_headers()
        params = {
            "deviceSn": device_sn,
            "timeDimension": time_dimension,
            "pageNum": str(max(1, int(page_num))),
            "pageSize": str(clamped_size),
        }
        if date_str:
            params["dateStr"] = date_str

        try:
            async with self.session.get(self.API_URL_DEVICE_ENERGY, headers=headers, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    code = data.get("code")
                    if code in (200, 0) and "data" in data and isinstance(data["data"], dict):
                        return data["data"]
                    elif code in (999, 998):
                        if not _retried:
                            _LOGGER.warning("Token expired during energy data fetch for %s, re-authenticating", device_sn)
                            await self._reauthenticate_openapi(used_token)
                            return await self.get_device_energy_data(
                                device_sn,
                                time_dimension,
                                date_str,
                                page_num,
                                page_size,
                                _retried=True,
                            )
                        _LOGGER.warning("Energy data fetch for %s still returned code %s after retry", device_sn, code)
                    elif code == 2001528:
                        self._handle_permission_denied(device_sn, "energy data")
                        return {}
                    else:
                        _LOGGER.debug("Energy data query returned code %s for %s: %s", code, device_sn, data.get("message"))
                elif response.status in (401, 403):
                    self._handle_permission_denied(device_sn, f"energy data (HTTP {response.status})")
                    return {}
        except FelicityAuthError:
            raise
        except Exception as err:
            _LOGGER.warning("Failed to fetch energy data for device %s: %s", device_sn, err)
        return {}

    async def get_device_history_data(
        self,
        device_sn: str,
        date_str: str | None = None,
        page_num: int = 1,
        page_size: int = 10,
        _retried: bool = False,
    ) -> dict:
        """Fetch historical real-time snapshot records for a device from OpenAPI."""
        if not await self._ensure_openapi_authenticated():
            return {}
        used_token = self.openapi_bearer_token or self.bearer_token

        clamped_size = max(1, min(int(page_size), MAX_OPENAPI_PAGE_SIZE))
        _LOGGER.debug("Fetching history data for device %s", device_sn)
        headers = self._openapi_headers()
        url = f"{self.API_URL_DEVICE_HISTORY}{device_sn}"
        params = {
            "pageNum": str(max(1, int(page_num))),
            "pageSize": str(clamped_size),
        }
        if date_str:
            params["dateStr"] = date_str

        try:
            async with self.session.get(url, headers=headers, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    code = data.get("code")
                    if code in (200, 0) and "data" in data and isinstance(data["data"], dict):
                        return data["data"]
                    elif code in (999, 998):
                        if not _retried:
                            _LOGGER.warning("Token expired during history data fetch for %s, re-authenticating", device_sn)
                            await self._reauthenticate_openapi(used_token)
                            return await self.get_device_history_data(
                                device_sn,
                                date_str,
                                page_num,
                                page_size,
                                _retried=True,
                            )
                        _LOGGER.warning("History data fetch for %s still returned code %s after retry", device_sn, code)
                    elif code == 2001528:
                        self._handle_permission_denied(device_sn, "history data")
                        return {}
                    else:
                        _LOGGER.debug("History data query returned code %s for %s: %s", code, device_sn, data.get("message"))
                elif response.status in (401, 403):
                    self._handle_permission_denied(device_sn, f"history data (HTTP {response.status})")
                    return {}
        except FelicityAuthError:
            raise
        except Exception as err:
            _LOGGER.warning("Failed to fetch history data for device %s: %s", device_sn, err)
        return {}

    async def get_device_power_data(self, device_sn: str, _retried: bool = False) -> dict:
        """Fetch normalized real-time power flow metrics and plantId for a device from OpenAPI."""
        if (
            self.has_openapi_permissions is False
            or "device_power" in self._unsupported_optional_endpoints
        ):
            return {}
        if not await self._ensure_openapi_authenticated():
            return {}
        used_token = self.openapi_bearer_token or self.bearer_token

        headers = self._openapi_headers()
        url = f"{self.API_URL_DEVICE_POWER}{device_sn}"
        try:
            async with self.session.get(url, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    code = data.get("code")
                    if code in (200, 0) and isinstance(data.get("data"), dict):
                        return data["data"]
                    elif code in (999, 998) and not _retried:
                        await self._reauthenticate_openapi(used_token)
                        return await self.get_device_power_data(device_sn, _retried=True)
                    elif code == 2001528:
                        self._mark_optional_endpoint_unsupported("device_power")
                        return {}
                elif response.status in (401, 403):
                    self._mark_optional_endpoint_unsupported("device_power")
                    return {}
        except FelicityAuthError:
            raise
        except Exception as err:
            _LOGGER.debug("Failed to fetch device power data for %s: %s", device_sn, err)
        return {}

    async def get_plants_list(
        self,
        page_num: int = 1,
        page_size: int = 50,
        plant_name: str | None = None,
        _retried: bool = False,
    ) -> list[dict]:
        """Fetch plants registered under the account from OpenAPI."""
        if (
            self.has_openapi_permissions is False
            or "plants_list" in self._unsupported_optional_endpoints
        ):
            return []
        if not await self._ensure_openapi_authenticated():
            return []
        used_token = self.openapi_bearer_token or self.bearer_token

        clamped_size = max(1, min(int(page_size), MAX_OPENAPI_PAGE_SIZE))
        headers = self._openapi_headers()
        params: dict[str, str] = {
            "pageNum": str(max(1, int(page_num))),
            "pageSize": str(clamped_size),
        }
        if plant_name:
            params["plantName"] = plant_name

        try:
            async with self.session.get(self.API_URL_PLANTS_LIST, headers=headers, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    code = data.get("code")
                    if code in (200, 0) and isinstance(data.get("data"), dict):
                        items = data["data"].get("dataList")
                        return items if isinstance(items, list) else []
                    elif code in (999, 998) and not _retried:
                        await self._reauthenticate_openapi(used_token)
                        return await self.get_plants_list(
                            page_num=page_num,
                            page_size=page_size,
                            plant_name=plant_name,
                            _retried=True,
                        )
                    elif code == 2001528:
                        self._mark_optional_endpoint_unsupported("plants_list")
                        return []
                elif response.status in (401, 403):
                    self._mark_optional_endpoint_unsupported("plants_list")
                    return []
        except FelicityAuthError:
            raise
        except Exception as err:
            _LOGGER.debug("Failed to fetch plants list: %s", err)
        return []

    async def get_plant_power_data(self, plant_id: str, _retried: bool = False) -> dict:
        """Fetch aggregated real-time power data for a plant from OpenAPI."""
        if (
            self.has_openapi_permissions is False
            or "plant_power" in self._unsupported_optional_endpoints
            or not plant_id
        ):
            return {}
        if not await self._ensure_openapi_authenticated():
            return {}
        used_token = self.openapi_bearer_token or self.bearer_token

        headers = self._openapi_headers()
        url = f"{self.API_URL_PLANT_POWER}{plant_id}"
        try:
            async with self.session.get(url, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    code = data.get("code")
                    if code in (200, 0) and isinstance(data.get("data"), dict):
                        return data["data"]
                    elif code in (999, 998) and not _retried:
                        await self._reauthenticate_openapi(used_token)
                        return await self.get_plant_power_data(plant_id, _retried=True)
                    elif code == 2001528:
                        self._mark_optional_endpoint_unsupported("plant_power")
                        return {}
                elif response.status in (401, 403):
                    self._mark_optional_endpoint_unsupported("plant_power")
                    return {}
        except FelicityAuthError:
            raise
        except Exception as err:
            _LOGGER.debug("Failed to fetch plant power data for %s: %s", plant_id, err)
        return {}

    async def get_plant_energy_data(
        self,
        plant_id: str,
        time_dimension: str = "day",
        date_str: str | None = None,
        page_num: int = 1,
        page_size: int = 10,
        start_time: str | None = None,
        end_time: str | None = None,
        _retried: bool = False,
    ) -> dict:
        """Fetch aggregated historical energy data (day/month/year/total) for a plant from OpenAPI."""
        if (
            self.has_openapi_permissions is False
            or "plant_energy" in self._unsupported_optional_endpoints
            or not plant_id
        ):
            return {}
        if not await self._ensure_openapi_authenticated():
            return {}
        used_token = self.openapi_bearer_token or self.bearer_token

        clamped_size = max(1, min(int(page_size), MAX_OPENAPI_PAGE_SIZE))
        headers = self._openapi_headers()
        params: dict[str, str] = {
            "plantId": str(plant_id),
            "timeDimension": time_dimension,
            "pageNum": str(max(1, int(page_num))),
            "pageSize": str(clamped_size),
        }
        if start_time and end_time:
            params["startTime"] = start_time
            params["endTime"] = end_time
        elif date_str:
            params["dateStr"] = date_str

        try:
            async with self.session.get(self.API_URL_PLANT_ENERGY, headers=headers, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    code = data.get("code")
                    if code in (200, 0) and isinstance(data.get("data"), dict):
                        return data["data"]
                    elif code in (999, 998) and not _retried:
                        await self._reauthenticate_openapi(used_token)
                        return await self.get_plant_energy_data(
                            plant_id,
                            time_dimension=time_dimension,
                            date_str=date_str,
                            page_num=page_num,
                            page_size=page_size,
                            start_time=start_time,
                            end_time=end_time,
                            _retried=True,
                        )
                    elif code == 2001528:
                        self._mark_optional_endpoint_unsupported("plant_energy")
                        return {}
                elif response.status in (401, 403):
                    self._mark_optional_endpoint_unsupported("plant_energy")
                    return {}
        except FelicityAuthError:
            raise
        except Exception as err:
            _LOGGER.warning("Failed to fetch plant energy data for %s: %s", plant_id, err)
        return {}

    async def get_user_info(self, _retried: bool = False) -> dict:
        """Fetch current authenticated user metadata (orgName, countryName, etc.) from OpenAPI."""
        if (
            self.has_openapi_permissions is False
            or "user_info" in self._unsupported_optional_endpoints
        ):
            return {}
        if not await self._ensure_openapi_authenticated():
            return {}
        used_token = self.openapi_bearer_token or self.bearer_token

        headers = self._openapi_headers()
        try:
            async with self.session.get(self.API_URL_USER_INFO, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    code = data.get("code")
                    if code in (200, 0) and isinstance(data.get("data"), dict):
                        return data["data"]
                    elif code in (999, 998) and not _retried:
                        await self._reauthenticate_openapi(used_token)
                        return await self.get_user_info(_retried=True)
                    elif code == 2001528:
                        self._mark_optional_endpoint_unsupported("user_info")
                        return {}
                elif response.status in (401, 403):
                    self._mark_optional_endpoint_unsupported("user_info")
                    return {}
        except FelicityAuthError:
            raise
        except Exception as err:
            _LOGGER.debug("Failed to fetch user info: %s", err)
        return {}

    async def get_device_snapshot(self, device_sn: str, _retried: bool = False) -> dict:
        await self._ensure_authenticated()
        used_token = self.bearer_token

        _LOGGER.debug("Fetching snapshot for device %s", device_sn)
        today_date_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        headers = {
            "accept": "application/json, text/plain, */*",
            "authorization": self.bearer_token,
            "content-type": "application/json",
            "Node": self.node_code,
        }
        payload = {
            "deviceSn": device_sn,
            "deviceType": "BP",
            "dateStr": today_date_str
        }

        async with self.session.post(self.API_URL_DEVICE_SNAPSHOT, headers=headers, json=payload) as response:
            response.raise_for_status()
            data = await response.json()

            code = data.get("code")
            if code in (999, 998):
                if not _retried:
                    _LOGGER.warning("Token expired during snapshot fetch for %s, re-authenticating", device_sn)
                    await self._reauthenticate(used_token)
                    return await self.get_device_snapshot(device_sn, _retried=True)
                raise ValueError(f"Token still expired after retry for {device_sn}: {data}")

            if "data" not in data:
                _LOGGER.error("Snapshot response missing 'data' field for %s: %s", device_sn, data)
                raise ValueError(f"Failed to get device snapshot: {data}")

            device_data = data["data"]
            if "productTypeEnum" not in device_data:
                _LOGGER.error("Snapshot response missing 'productTypeEnum' for %s: %s", device_sn, device_data)
                raise ValueError(f"Invalid device data: {device_data}")

            _LOGGER.info(
                "Snapshot received for %s (type=%s)",
                device_sn, device_data.get("productTypeEnum", "unknown")
            )
            return device_data

    # --- Private Methods ---

    def _is_logged_in(self) -> bool:
        if not self.bearer_token or not self.token_expiration:
            _LOGGER.debug("Not logged in: no token or expiration stored")
            return False
        now = datetime.now()
        if self.token_expiration <= now:
            _LOGGER.debug(
                "Token expired: expiration=%s, now=%s",
                self.token_expiration.strftime("%Y-%m-%d %H:%M:%S"),
                now.strftime("%Y-%m-%d %H:%M:%S")
            )
            return False
        return True

    def _token_entry_matches(self, item: dict) -> bool:
        if not isinstance(item, dict) or item.get("email") != self.email:
            return False
        stored_base = item.get("baseUrl")
        if stored_base is None:
            return self.base_url == SERVER_URLS[DEFAULT_SERVER]
        return stored_base.rstrip("/") == self.base_url

    async def _load_token_cache(self) -> None:
        if self._store is None:
            return
        try:
            stored = await self._store.async_load()
        except Exception as err:
            _LOGGER.warning("Failed to load cached token for %s: %s", self.email, err)
            return

        if not stored:
            _LOGGER.debug("No cached token found in storage for %s (%s)", self.email, self.base_url)
            return

        found = None
        if isinstance(stored, dict):
            if self._token_entry_matches(stored):
                found = stored
        elif isinstance(stored, list):
            found = next((item for item in stored if self._token_entry_matches(item)), None)

        if not found:
            _LOGGER.info("No matching saved token found for %s (%s)", self.email, self.base_url)
            return

        self.bearer_token = found.get("bearer")
        self.refresh_token = found.get("refreshToken")
        exp_val = found.get("exp")
        if exp_val:
            self.token_expiration = datetime.fromtimestamp(exp_val / 1000.0)
        _LOGGER.info("Loaded bearer token from storage for %s (%s)", self.email, self.base_url)

    async def _save_token_cache(self) -> None:
        if self._store is None or not self.bearer_token or not self.token_expiration:
            return

        exp_timestamp = int(self.token_expiration.timestamp() * 1000)
        token_entry = {
            "email": self.email,
            "baseUrl": self.base_url,
            "bearer": self.bearer_token,
            "refreshToken": self.refresh_token,
            "exp": exp_timestamp,
        }
        try:
            await self._store.async_save(token_entry)
            _LOGGER.info("Saved token in storage for %s", self.email)
        except Exception as err:
            _LOGGER.warning("Failed to save cached token for %s: %s", self.email, err)

    async def _refresh_token(self) -> bool:
        if not self.refresh_token:
            return False
        _LOGGER.info("Attempting to refresh access token for %s", self.email)
        headers = {
            "accept": "application/json, text/plain, */*",
            "content-type": "application/json",
            "Node": self.node_code,
        }
        payload = {"refreshToken": self.refresh_token}
        try:
            async with self.session.post(self.API_URL_REFRESH_TOKEN, headers=headers, json=payload) as response:
                if response.status == 200:
                    data = await response.json()
                    code = data.get("code")
                    if code in (200, 0) and "data" in data and isinstance(data["data"], dict):
                        token_data = data["data"]
                        new_token = token_data.get("token")
                        new_refresh = token_data.get("refreshToken")
                        if new_token:
                            clean_token = new_token.replace("Bearer_", "")
                            decrypted_token = jwt.decode(clean_token, options={"verify_signature": False})
                            self.token_expiration = datetime.fromtimestamp(decrypted_token["exp"])
                            self.bearer_token = new_token
                            if new_refresh:
                                self.refresh_token = new_refresh
                            _LOGGER.info("Access token successfully refreshed for %s", self.email)
                            await self._save_token_cache()
                            return True
                    _LOGGER.warning("Token refresh returned code %s: %s", code, data.get("message"))
        except Exception as err:
            _LOGGER.warning("Token refresh request failed for %s: %s", self.email, err)
        return False

    async def _load_devices_serial_numbers(self, _retried: bool = False) -> None:
        _LOGGER.debug("Fetching device list from API")
        headers = {
            "accept": "application/json, text/plain, */*",
            "authorization": self.bearer_token,
            "content-type": "application/json",
            "Node": self.node_code,
        }

        devices_sn: list[str] = []
        seen: set[str] = set()
        page_num = 1
        page_size = DEFAULT_DEVICE_LIST_PAGE_SIZE

        while page_num <= MAX_DEVICE_LIST_PAGES:
            payload = {
                "pageNum": page_num,
                "pageSize": page_size,
                "deviceSn": "",
                "status": "",
                "sampleFlag": "",
                "oscFlag": "",
            }

            async with self.session.post(self.API_URL_DEVICE_LIST, headers=headers, json=payload) as response:
                response.raise_for_status()
                data = await response.json()
                code = data.get("code")
                if code in (999, 998):
                    if not _retried:
                        _LOGGER.warning("Token expired during device list fetch, re-authenticating")
                        await self._reauthenticate(self.bearer_token)
                        await self._load_devices_serial_numbers(_retried=True)
                        return
                    raise ValueError(f"Token still expired during device list fetch (code {code})")
                if code == 1006062:
                    raise FelicityServerRegionError(
                        f"Server region mismatch on {self.base_url} (code 1006062): {data.get('message', '')}"
                    )
                if code not in (200, 0, None):
                    _LOGGER.warning("Device list page %d returned unexpected code %s; preserving cached list", page_num, code)
                    return
                res_data = data.get("data")
                if not isinstance(res_data, dict):
                    _LOGGER.warning("Device list page %d missing dict 'data'; preserving cached list", page_num)
                    return
                data_list = res_data.get("dataList", [])
                for device in data_list:
                    sn = device.get("deviceSn") if isinstance(device, dict) else None
                    if sn and sn not in seen:
                        seen.add(sn)
                        devices_sn.append(sn)

                total_pages = None
                if isinstance(res_data, dict) and res_data.get("totalPage") not in (None, ""):
                    try:
                        total_pages = int(res_data["totalPage"])
                    except (ValueError, TypeError):
                        total_pages = None

                if not data_list:
                    break
                if total_pages is not None:
                    if page_num >= total_pages:
                        break
                elif len(data_list) < page_size:
                    break
                page_num += 1

        _LOGGER.info(
            "Device list loaded: %d device(s) found — %s",
            len(devices_sn), devices_sn
        )
        self.devices_serial_numbers = devices_sn

    async def _login(self) -> None:
        _LOGGER.info("Logging in to Felicity Solar as %s", self.email)
        password_hash = await self._generate_password_hash(self.password)
        headers = {
            "accept": "application/json, text/plain, */*",
            "content-type": "application/json",
            "Node": self.node_code,
        }
        payload = {
            "userName": self.email,
            "password": password_hash,
            "version": "1.0"
        }

        async with self.session.post(self.API_URL_USER_LOGIN, headers=headers, json=payload) as response:
            response.raise_for_status()
            data = await response.json()

            code = data.get("code")
            if code == 1002006:
                _LOGGER.error("Login failed — Incorrect password for %s", self.email)
                raise FelicityAuthError("Wrong password (code 1002006).")
            elif code == 1002001:
                _LOGGER.error("Login failed — Account not activated for %s", self.email)
                raise FelicityAuthError("Account not activated (code 1002001).")
            elif code == 1006062:
                _LOGGER.error(
                    "Login failed — Wrong server region for %s on %s (code 1006062): %s",
                    self.email,
                    self.base_url,
                    data.get("message"),
                )
                raise FelicityServerRegionError(
                    f"Server region mismatch on {self.base_url} (code 1006062): {data.get('message', '')}"
                )

            res_data = data.get("data", {})
            bearer = res_data.get("token") if isinstance(res_data, dict) else None
            refresh = res_data.get("refreshToken") if isinstance(res_data, dict) else None

            if not bearer:
                _LOGGER.error("Login failed — no token in response: %s", data)
                raise ValueError("Token missing from login response.")

            clean_token = bearer.replace("Bearer_", "")
            try:
                decrypted_token = jwt.decode(
                    clean_token, options={"verify_signature": False})
            except Exception as e:
                _LOGGER.error("Failed to decode JWT token: %s", e)
                raise ValueError(f"Failed to decode token: {e}")

            self.token_expiration = datetime.fromtimestamp(
                decrypted_token["exp"])
            self.bearer_token = bearer
            if refresh:
                self.refresh_token = refresh

            _LOGGER.info(
                "Login successful for %s, token expires at %s",
                self.email,
                self.token_expiration.strftime("%Y-%m-%d %H:%M:%S")
            )
            await self._save_token_cache()

    async def _generate_password_hash(self, password: str) -> str:
        try:
            public_key_str = await self._extract_public_key()
        except Exception as err:
            _LOGGER.warning(
                "Failed to extract RSA public key from %s (%s); falling back to documented public key",
                self.LOGIN_URL,
                err,
            )
            public_key_str = DEFAULT_RSA_PUBLIC_KEY
        key = RSA.import_key(public_key_str)
        cipher = PKCS1_v1_5.new(key)
        encrypted = cipher.encrypt(password.encode("utf-8"))
        return base64.b64encode(encrypted).decode("utf-8")

    async def _extract_public_key(self) -> str:
        _LOGGER.info("Extracting RSA public key from Felicity Solar login page")
        async with self.session.get(self.LOGIN_URL) as response:
            response.raise_for_status()
            combined_text = await response.text()

        _LOGGER.debug("Parsing login page HTML for JS bundle URLs")

        head_match = re.search(
            r"<head[^>]*>([\s\S]*?)<\/head>", combined_text, re.IGNORECASE)
        head_content = head_match.group(1) if head_match else ""

        script_src_regex = re.compile(
            r'(?:href|src)=["\']([^"\']*/index\.[^"\']*\.js)["\']', re.IGNORECASE)
        match = script_src_regex.search(head_content)
        script_urls = []

        if match:
            index_url = match.group(1)
            _LOGGER.info("Found main JS bundle: %s", index_url)
            try:
                absolute_index_url = urljoin(self.LOGIN_URL, index_url)
                async with self.session.get(absolute_index_url) as index_res:
                    if index_res.status == 200:
                        index_text = await index_res.text()
                        combined_text += "\n\n" + index_text
                        _LOGGER.debug("Main JS bundle fetched (%d bytes), searching for login route", len(index_text))

                        login_route_regex = re.compile(
                            r'path:\s*["\']/login["\'][\s\S]*?component:\s*\(\)\s*=>[\s\S]*?\[(.*?)\]')
                        login_match = login_route_regex.search(index_text)

                        if login_match:
                            asset_regex = re.compile(
                                r'["\']([^"\']*/index\.[^"\']*\.js)["\']')
                            script_urls.extend(
                                asset_regex.findall(login_match.group(1)))
                            _LOGGER.info("Found %d login-related JS bundle(s): %s", len(script_urls), script_urls)
                        else:
                            _LOGGER.warning("Login route pattern not found in main JS bundle")
            except Exception as err:
                _LOGGER.error(f"Failed to fetch main index script: {err}")

        _LOGGER.info("Fetching %d login JS bundle(s) to find public key", len(script_urls))
        for src in script_urls:
            absolute_url = urljoin(self.LOGIN_URL, src)
            try:
                async with self.session.get(absolute_url) as script_res:
                    if script_res.status == 200:
                        script_text = await script_res.text()
                        combined_text += "\n\n" + script_text
                        _LOGGER.debug("Fetched %s (%d bytes)", src, len(script_text))
            except Exception as err:
                _LOGGER.error("Failed to fetch script %s: %s", absolute_url, err)

        _LOGGER.debug("Searching for setPublicKey() in combined JS text")
        set_public_key_regex = re.compile(
            r"setPublicKey\s*\(\s*([a-zA-Z0-9_$]+)\s*\)")
        pk_match = set_public_key_regex.search(combined_text)

        if not pk_match:
            _LOGGER.error("Could not find setPublicKey() call in any JS bundle — the Felicity Solar website may have changed")
            raise ValueError("Could not find setPublicKey() call")

        var_name = pk_match.group(1)
        _LOGGER.debug("Found setPublicKey(%s), searching for its value assignment", var_name)
        escaped_var_name = re.escape(var_name)

        assignment_regex = re.compile(
            escaped_var_name + r"\s*=\s*(['\"`])(.*?)\1")
        matches = assignment_regex.findall(combined_text)

        if not matches:
            _LOGGER.error(
                "Could not find string assignment for variable '%s' — the Felicity Solar website may have changed", var_name
            )
            raise ValueError(
                f"Could not find the string assignment for the variable '{var_name}'.")

        # Find the longest matched string
        extracted_value = max([m[1] for m in matches], key=len)
        _LOGGER.info("RSA public key successfully extracted (%d chars)", len(extracted_value))

        return f"-----BEGIN PUBLIC KEY-----\n{extracted_value}\n-----END PUBLIC KEY-----"
