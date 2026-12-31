"""Shared Home Assistant test mocks for running unit tests outside an HA venv."""

from __future__ import annotations

import sys
import types
from unittest.mock import MagicMock


class FakeStore:
    """In-memory async stand-in for homeassistant.helpers.storage.Store."""

    _registry: dict[str, object] = {}

    def __init__(self, hass, version: int, key: str):
        self.hass = hass
        self.version = version
        self.key = key
        self.removed = False

    async def async_load(self):
        return self._registry.get(self.key)

    async def async_save(self, data) -> None:
        self._registry[self.key] = data

    async def async_remove(self) -> None:
        self.removed = True
        self._registry.pop(self.key, None)


class AbortFlow(Exception):
    """Minimal stand-in for homeassistant.data_entry_flow.AbortFlow."""

    def __init__(self, reason: str, description_placeholders=None):
        super().__init__(reason)
        self.reason = reason
        self.description_placeholders = description_placeholders


def ensure_ha_helper_mocks() -> None:
    """Install mocks for aiohttp_client, storage, service, and data_entry_flow helpers."""
    helpers = sys.modules.get("homeassistant.helpers")
    if helpers is None:
        helpers = types.ModuleType("homeassistant.helpers")
        sys.modules["homeassistant.helpers"] = helpers

    if "homeassistant.helpers.aiohttp_client" not in sys.modules:
        aiohttp_client = types.ModuleType("homeassistant.helpers.aiohttp_client")
        aiohttp_client.async_get_clientsession = MagicMock(return_value=MagicMock(name="ha_shared_session"))
        sys.modules["homeassistant.helpers.aiohttp_client"] = aiohttp_client
        helpers.aiohttp_client = aiohttp_client

    if "homeassistant.helpers.storage" not in sys.modules:
        storage_mod = types.ModuleType("homeassistant.helpers.storage")
        storage_mod.Store = FakeStore
        sys.modules["homeassistant.helpers.storage"] = storage_mod
        helpers.storage = storage_mod

    if "homeassistant.helpers.service" not in sys.modules:
        service_mod = types.ModuleType("homeassistant.helpers.service")
        service_mod.async_register_admin_service = MagicMock()
        sys.modules["homeassistant.helpers.service"] = service_mod
        helpers.service = service_mod

    if "homeassistant.data_entry_flow" not in sys.modules:
        def_mod = types.ModuleType("homeassistant.data_entry_flow")
        def_mod.AbortFlow = AbortFlow
        sys.modules["homeassistant.data_entry_flow"] = def_mod
        if "homeassistant" in sys.modules:
            sys.modules["homeassistant"].data_entry_flow = def_mod

    ha_core = sys.modules.get("homeassistant.core")
    if ha_core is not None and not hasattr(getattr(ha_core, "SupportsResponse", None), "OPTIONAL"):
        sr = types.SimpleNamespace(NONE="none", OPTIONAL="optional", ONLY="only")
        ha_core.SupportsResponse = sr
