# EGM Drift Report (2026-12-28)

All findings from the initial bootstrap drift pass have been resolved in code, tests (`tests/test_drift_fixes.py`, `tests/test_battery.py`), `services.yaml`, and all three `README.md` contracts.

## custom_components/felicity_solar/README.md

No drift detected.

## custom_components/README.md

No drift detected.

## README.md

No drift detected.

## Resolution Summary
- Aligned battery warning key in `custom_components/felicity_solar/coordinator.py` (`"warnMsg"`) with `sensors_battery.py` (`key="warnMsg"`).
- Added `FelicityAuthError` in `custom_components/felicity_solar/api.py` (codes `1002006`/`1002001`), propagated past OpenAPI `except Exception` handlers and per-device coordinator handling, and raised `ConfigEntryAuthFailed` in `coordinator.py` to trigger the existing HA reauth flow.
- Called `_handle_permission_denied()` on code `2001528` inside `FelicitySolarAPI.set_device_setting`.
- Added disabled-by-default `acGridFrequencyL2` and `acGridFrequencyL3` sensor descriptions in `custom_components/felicity_solar/sensors_inverter.py` (`107` inverter sensors total; `50` battery sensors total).
- Documented `voltage`, `start_day`, `stop_day`, and `days_of_effective_week` under `set_eco_rule.fields` in `custom_components/felicity_solar/services.yaml`.
- Updated the root `README.md` HA compatibility badge (`2026.02.2+`), `set_eco_rule` feature note, and blueprint invariants; updated sensor counts in both `custom_components/README.md` and `custom_components/felicity_solar/README.md`.
