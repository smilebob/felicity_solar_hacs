from urllib.parse import urlparse

DOMAIN = "felicity_solar"
CONF_EMAIL = "email"
CONF_PASSWORD = "password"
CONF_UPDATE_INTERVAL = "update_interval"
DEFAULT_UPDATE_INTERVAL = 120
CONF_ENABLE_REMOTE_CONTROLS = "enable_remote_controls"
DEFAULT_ENABLE_REMOTE_CONTROLS = True

CONF_SERVER = "server"
CONF_CUSTOM_SERVER_URL = "custom_server_url"

SERVER_INTERNATIONAL = "international"
SERVER_EUROPE = "europe"
DEFAULT_SERVER = SERVER_INTERNATIONAL

SERVER_URLS: dict[str, str] = {
    SERVER_INTERNATIONAL: "https://shine-api.felicitysolar.com",
    SERVER_EUROPE: "https://shine-api-eu.felicitysolar.com",
}

OPENAPI_SERVER_URLS: dict[str, str] = {
    SERVER_INTERNATIONAL: "https://open-api.felicitysolar.com",
    SERVER_EUROPE: "https://open-api-eu.felicitysolar.com",
}

SERVER_NODE_CODES: dict[str, str] = {
    SERVER_INTERNATIONAL: "INT",
    SERVER_EUROPE: "EU",
}


def resolve_openapi_base_url(base_url: str, node_code: str | None = None) -> str:
    """Resolve the dedicated OpenAPI base URL for a given Shine API base URL."""
    cleaned = (base_url or SERVER_URLS[DEFAULT_SERVER]).strip().rstrip("/")
    if cleaned == SERVER_URLS[SERVER_INTERNATIONAL]:
        return OPENAPI_SERVER_URLS[SERVER_INTERNATIONAL]
    if cleaned == SERVER_URLS[SERVER_EUROPE]:
        return OPENAPI_SERVER_URLS[SERVER_EUROPE]
    return cleaned


def resolve_node_code(server: str | None = None, base_url: str | None = None) -> str:
    """Resolve the Felicity Solar HTTP `Node` header value ('INT' or 'EU')."""
    if server in SERVER_NODE_CODES:
        return SERVER_NODE_CODES[server]
    if base_url and "-eu." in base_url.lower():
        return SERVER_NODE_CODES[SERVER_EUROPE]
    return SERVER_NODE_CODES[DEFAULT_SERVER]


def resolve_entry_node_code(entry_data: dict, entry_options: dict | None = None) -> str:
    """Resolve the active `Node` header code from ConfigEntry options and data."""
    options = entry_options or {}
    server = options[CONF_SERVER] if CONF_SERVER in options else entry_data.get(CONF_SERVER, DEFAULT_SERVER)
    base_url = resolve_entry_server_url(entry_data, entry_options)
    return resolve_node_code(server, base_url)


def resolve_server_url(server: str | None = None, custom_url: str | None = None) -> str:
    """Resolve and validate the Felicity Solar API base URL.

    If custom_url is non-empty after stripping whitespace, it must use the https
    scheme with a valid hostname, no whitespace, no embedded credentials, and no
    params/query/fragment components; it overrides the preset server selection.
    """
    cleaned_custom = (custom_url or "").strip()
    if cleaned_custom:
        if any(ch.isspace() for ch in cleaned_custom):
            raise ValueError(f"Invalid custom server URL: {cleaned_custom!r}")
        parsed = urlparse(cleaned_custom)
        if (
            parsed.scheme != "https"
            or not parsed.netloc
            or not parsed.hostname
            or ";" in parsed.netloc
            or parsed.params
            or parsed.query
            or parsed.fragment
            or parsed.username is not None
            or parsed.password is not None
        ):
            raise ValueError(f"Invalid custom server URL: {cleaned_custom!r}")
        return cleaned_custom.rstrip("/")

    selected = server if server in SERVER_URLS else DEFAULT_SERVER
    return SERVER_URLS[selected]


def resolve_entry_server_url(entry_data: dict, entry_options: dict | None = None) -> str:
    """Resolve the active API base URL from ConfigEntry options (taking precedence by key) and data."""
    options = entry_options or {}
    server = options[CONF_SERVER] if CONF_SERVER in options else entry_data.get(CONF_SERVER, DEFAULT_SERVER)
    custom_url = (
        options[CONF_CUSTOM_SERVER_URL]
        if CONF_CUSTOM_SERVER_URL in options
        else entry_data.get(CONF_CUSTOM_SERVER_URL, "")
    )
    return resolve_server_url(server, custom_url)
