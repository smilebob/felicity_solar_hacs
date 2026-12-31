# ☀️ Felicity Solar & Felicity ESS for Home Assistant (FSolar / Shine HACS Integration)

🇬🇧 **English** | 🇫🇷 **[Lire en Français](README.fr.md)** | 🌐 **[Documentation & Setup Guide](https://smilebob.github.io/ha-felicity-solar-ess/)**

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=smilebob&repository=ha-felicity-solar-ess&category=integration)

[![HACS Integration](https://img.shields.io/badge/HACS-Integration-orange.svg?style=for-the-badge)](https://github.com/smilebob/ha-felicity-solar-ess)
[![GitHub Release](https://img.shields.io/github/v/release/smilebob/ha-felicity-solar-ess?style=for-the-badge&color=brightgreen)](https://github.com/smilebob/ha-felicity-solar-ess/releases)
[![Validate & Hassfest](https://img.shields.io/github/actions/workflow/status/smilebob/ha-felicity-solar-ess/validate.yml?branch=main&style=for-the-badge&label=Hassfest%20%26%20HACS)](https://github.com/smilebob/ha-felicity-solar-ess/actions/workflows/validate.yml)
[![HA Compatibility](https://img.shields.io/badge/Home%20Assistant-2026.02.2%2B-blue.svg?style=for-the-badge&logo=home-assistant)](https://www.home-assistant.io)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg?style=for-the-badge)](LICENSE)

> **Plug-and-play Home Assistant integration for Felicity Solar (`FelicitySolar`), Felicity ESS (`FelicityESS`), FSolar, and Shine Felicity Solar inverters & lithium batteries — zero RS485 wiring required.**

---

## 🌟 Overview: Connect Felicity Solar & Felicity ESS to Home Assistant in 2 Minutes

Looking for a **Home Assistant integration for Felicity Solar or Felicity ESS**? This HACS custom integration connects directly to your existing **FSolar**, **Felicity ESS**, or **Shine Felicity Solar** Wi-Fi/Ethernet smart datalogger account — bringing **real-time solar telemetry, LiFePO4 battery BMS diagnostics, plant-level energy totals, and bidirectional inverter remote control** into Home Assistant without opening your inverter or running RS485 Modbus cables.

### Why Choose This Integration?
* **Zero Extra Hardware**: Uses the stock Wi-Fi / Ethernet datalogger stick included with your Felicity Solar or Felicity ESS equipment.
* **International (`INT`) & Europe (`EU`) Cloud Support**: Native support for both `shine-api.felicitysolar.com` (`INT`) and migrated European accounts on `shine-api-eu.felicitysolar.com` (`EU`, resolving **FSolar Error `1006062`**).
* **Universal Remote Control (OpenAPI + Shine Fallback)**: Full remote parameter control (`select`, `number`, `switch`, Time-of-Use / ECO rules) via the official Felicity OpenAPI, **with automatic Shine Portal fallback** so standard residential accounts (even without enterprise OpenAPI privileges / error `2001528`) can read and write standard portal-exposed inverter settings! *(ECO / TOU rule scheduling via `set_eco_rule` requires Felicity OpenAPI access.)*
* **Inverters + Lithium Batteries + Solar Plants**: Monitors T-REX / IVEM / IVGM inverters, LUX / FLA / FLB / LPBF / LPBA 48V & 51.2V LiFePO4 battery packs, and aggregated site/plant power.
* **100% Home Assistant Energy Dashboard Ready**: Native `device_class: energy` and `state_class: total_increasing` sensors for solar production, battery charge/discharge, grid import/export, and home load.

> [!NOTE]
> **Community Extended Fork & Attribution**  
> Originally created by **[Matheus Tavares Trindade](https://github.com/matheustavarestrindade/felicity_solar_hacs)**, this actively maintained **Smilebob Edition** expands the foundation with European (`EU`) & International (`INT`) regional servers, OpenAPI v2 + automatic Shine Portal bidirectional control fallback, Dual/Quad MPPT, 3-phase Grid/EPS telemetry, 16-cell BMS diagnostics, plant-level sensors, Home Assistant Diagnostics, and English/French translations.

---

## 🔍 Which Felicity Home Assistant Integration Should You Use?

Several community integrations exist for Felicity equipment depending on your hardware and connection preference:

| Feature | **Felicity Solar & Felicity ESS (`smilebob/ha-felicity-solar-ess`)** | Local Modbus RS485 (`ha_felicity` / `fsolar_modbus`) | Local Battery Wi-Fi (`ha-felicity-solar-local`) |
| :--- | :---: | :---: | :---: |
| **Extra Wiring / Dongle Needed** | **None (Uses stock Wi-Fi/Ethernet stick)** | Requires RS485-USB or RS485-TCP adapter | None (Onboard BL602 battery Wi-Fi) |
| **Hybrid & Off-Grid Inverters** | ✅ Yes (T-REX, IVGM, IVEM, IVPM, HF/LF) | ✅ Yes (Model-dependent registers) | ❌ Batteries only |
| **Felicity ESS Lithium Batteries (BMS)** | ✅ Yes (SOC, SOH, Temps, Cells 1–16) | ⚠️ Via inverter BMS pass-through | ✅ Yes (Direct local TCP) |
| **FSolar / Felicity ESS / Shine Apps** | ✅ **100% Compatible (EU & INT servers)** | N/A (Local serial bus) | N/A (Local TCP) |
| **Bidirectional Remote Control & TOU** | ✅ **Yes (OpenAPI + Shine Portal Fallback)** | ✅ Yes (Modbus register writes) | ❌ Read-only telemetry |
| **Multi-Site / Remote Property Support** | ✅ Yes (Works anywhere over HTTPS) | ❌ Must be on same local LAN/bus | ❌ Must be on same local LAN |

*(Tip: You can even run this Cloud integration alongside a local battery or Modbus integration for redundant monitoring!)*

---

## 📱 Compatible Apps & Supported Hardware Models

### Mobile Apps & Cloud Portals
If you log in with any of the official Felicity apps, your existing email and password work out of the box:

| Official App / Web Portal | Compatibility | Supported Regions |
| :--- | :---: | :--- |
| **Felicity ESS App** (iOS / Android) | ✅ Supported | Europe (`EU`) & International (`INT`) |
| **FSolar App** (iOS / Android) | ✅ Supported | Europe (`EU`) & International (`INT`) |
| **Shine Felicity Solar** (`shine.felicitysolar.com`) | ✅ Supported | Europe (`EU`) & International (`INT`) + Custom URL |

### Supported Felicity Solar & Felicity ESS Hardware
* **T-REX Hybrid Inverters (Single-Phase & Three-Phase, Low & High Voltage)**:
  `T-REX-5KLP1G01`, `T-REX-6KLP1G01`, `T-REX-8KLP3G01`, `T-REX-10KLP1G01`, `T-REX-10KLP3G01`, `T-REX-12KLP3G01`, `T-REX-15KHP3G01`, `T-REX-25KHP3G01`, `T-REX-50KHP3G01`, and Apollo series.
* **IVGM / IVEM / IVPM / IVPS Solar Inverters**:
  `IVGM4648`, `IVGM5048`, `IVGM8048`, `IVEM3024`, `IVEM5048`, `IVEM6048`, `IVEM8048`, plus High-Frequency (HF) and Low-Frequency (LF) off-grid inverters.
* **Felicity ESS LiFePO4 Lithium Battery Packs (48V / 51.2V & HV BMS)**:
  * **LUX Series**: `LUX-E-48100LG03`, `LUX-E-48200LG03`, `LUX-E-48250LG03`, `LUX-X-48100LG01`, `LUX-X-96050HG01`, `LUX-Y-48300LG01`
  * **FLA / FLB / FLS Series**: `FLA48100`, `FLA48200`, `FLA48300`, `FLB48314TG1`, `FLS48100`
  * **LPBF / LPBA Series**: `LPBF48150`, `LPBF48200`, `LPBF48250`, `LPBF48300`, `LPBA48100`, `LPBA48170`, `LPBA48200`
* **Accessories & Smart Meters**: Wi-Fi / Ethernet Smart Dataloggers, external CT clamps, Chint / Eastron energy meters, Smart Load ports, and AC Generators.

---

## ✨ Key Features & Entities

### ⚡ 1. Solar PV Production (Dual & Quad MPPT) + Plant Aggregation
* **4 Independent MPPT Strings**: Dedicated voltage (`V`), current (`A`), and power (`W`) sensors for **PV1, PV2, PV3, and PV4**.
* **Smart Total PV Power**: Automatically sums active MPPT strings when aggregate power is omitted by firmware.
* **Solar Plant / Site Sensors**: Aggregated plant power, daily solar energy, and site status across multi-inverter installations.
* **Rated Power & Operating State**: Automatic nameplate kW detection and human-readable inverter states (`Standby`, `Line Mode`, `Off-Grid`, `Bypass`, `PV Charge`, `Gen Mode`, `Fault`) plus active alarm count and warning message sensors.

### 🔋 2. Felicity ESS Lithium Battery & 16-Cell BMS Diagnostics
* **Pack Telemetry**: Battery Voltage, Current, Power, State of Charge (**SOC %**), State of Health (**SOH %**), Rated Capacity (`Ah`), Rated Energy (`kWh`), and Remaining Energy (`kWh`).
* **Cell-Level Health**: Max Cell Voltage (`mV`), Min Cell Voltage (`mV`), Min/Max Cell index numbers, **`dV Cells`** (cell imbalance delta in `mV`), and individual **Cell Voltages 1 to 16**.
* **Dynamic BMS Limits & Temperatures**: Charge/discharge voltage & current limits (`BMSLCVolt`, `BMSLDVolt`, `BMSLCCurr`, `BMSLDCurr`), BMS communication link status, and thermal probes 1–4.

### 📊 3. 100% Home Assistant Energy Dashboard Integration
Ready-to-map cumulative (`_total`) and daily (`_today`) `kWh` sensors:
* **Solar Production**: `energyPvToday`, `energyPvTotal`
* **Battery Charge & Discharge**: `energyBatteryChargeToday`, `energyBatteryChargeTotal`, `energyBatteryDischargeToday`, `energyBatteryDischargeTotal`
* **Grid Import & Export (Feed-in)**: `energyGridImportToday`, `energyGridImportTotal`, `energyGridFeedToday`, `energyGridFeedTotal`
* **Home Load Consumption**: `energyLoadToday`, `energyLoadTotal`

### 🎛️ 4. Bidirectional Remote Control (OpenAPI + Automatic Shine Portal Fallback)
Automate your solar self-consumption, dynamic electricity tariffs (Tempo, Tibber, Nord Pool, Octopus), and peak shaving directly from Home Assistant:
* **`select` Controls**: `Work Mode` (Selling First, Zero Export to Load, Zero Export to CT / General, Backup, Eco), `Charging Priority`, `Energy Priority` (Battery First, Load First), `Zero Export Mode`, `AC Output Frequency` (50/60 Hz), `Battery Model`.
* **`number` Controls**: Battery Max Charge/Discharge Current (`A`), On-Grid & Off-Grid Discharge Depth (`SOC %`), Absorption & Float Charge Voltage (`V`), Grid Charge Current, Generator Charge Current & Start/Stop SOC, Zero-Export Adjustment Power (`W`).
* **`switch` Controls**: `Grid Charge Enable`, `Time of Use (TOU) Enable`, `Grid Peak Shaving`, `Inverter Remote Standby`, `AC Output Relay`, `Generator Charge Enable`, `Buzzer`, `LCD Backlight`, `Anti-Islanding`, `Overload Auto-Reset` (can also be toggled read-only via the `Enable Remote Controls` option).

### 🔌 5. Home Assistant Automation Actions (`services.yaml`)
* `felicity_solar.set_eco_rule`: Schedule automated **Time-of-Use (TOU) / Economic Mode** charging & discharging slots (Rules 1–10) with start/stop times, power, voltage, target SOC, date ranges, and active weekdays *(requires Felicity OpenAPI access; not supported over the Shine Portal fallback)*.
* `felicity_solar.set_device_setting` *(admin-only)*: Send custom key-value parameter payloads to any inverter (destructive reset/clear parameters are refused).
* `felicity_solar.query_energy_data` & `felicity_solar.query_history_data`: Query day, month, year, or lifetime historical aggregates and telemetry snapshots.

### 🌐 6. 3-Phase Grid, Backup (EPS), Smart Load & Generator
* Full **Single-Phase & 3-Phase (L1, L2, L3)** voltages, currents, frequencies, and active power for both **Grid** and **Backup / EPS** ports, plus dedicated **Smart Load** and **Generator** telemetry.

---

## 🚀 Quick Installation (1-Click HACS)

### Option A: One-Click HACS Install (Recommended)

1. Click the button below to open this repository directly inside HACS on your Home Assistant instance:

   [![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=smilebob&repository=ha-felicity-solar-ess&category=integration)

2. *(If adding manually in HACS)*: Open **HACS** → **Integrations** → top-right menu (**⋮**) → **Custom repositories**, paste `https://github.com/smilebob/ha-felicity-solar-ess`, choose **Integration**, and click **Add**.
3. Click **Download** on **Felicity Solar & Felicity ESS (FSolar)**.
4. **Restart Home Assistant**.

### Option B: Manual Installation
1. Download the [latest GitHub release](https://github.com/smilebob/ha-felicity-solar-ess/releases) or clone this repository.
2. Copy `custom_components/felicity_solar` into `<config>/custom_components/felicity_solar`.
3. **Restart Home Assistant**.

---

## ⚙️ Configuration (International & Europe `EU` Servers)

1. In Home Assistant, go to **Settings** → **Devices & Services** → **+ Add Integration**.
2. Search for **Felicity Solar** or **Felicity ESS**.
3. Enter your cloud login details:
   * **Email & Password**: Your **Felicity ESS**, **FSolar**, or **Shine Felicity Solar** app credentials.
   * **Server Region**:
     * **Europe / EU** (`shine-api-eu.felicitysolar.com`, `Node: EU`): Choose this if your account is hosted in Europe (France, Germany, Spain, Netherlands, Belgium, Poland, Italy, Portugal, UK, etc.) or if you encountered error `1006062`.
     * **International** (`shine-api.felicitysolar.com`, `Node: INT`): Default global cloud server.
   * **Custom API Server URL (optional)**: Leave blank unless using a custom endpoint.
4. Click **Submit** — all inverters, lithium battery packs, and solar plants on your account are discovered automatically!

---

## 📈 Home Assistant Energy Dashboard Mapping

Open **Settings** → **Dashboards** → **Energy** and assign:

| Energy Dashboard Section | Recommended Sensor |
| :--- | :--- |
| **Grid consumption** | `sensor.felicity_inverter_<SN>_grid_import_today` (or `_total`) |
| **Return to grid** | `sensor.felicity_inverter_<SN>_grid_feed_in_today` (or `_total`) |
| **Solar production** | `sensor.felicity_inverter_<SN>_solar_energy_today` (or `_total`) |
| **Battery energy going in** | `sensor.felicity_inverter_<SN>_battery_charge_energy_today` (or `_total`) |
| **Battery energy coming out** | `sensor.felicity_inverter_<SN>_battery_discharge_energy_today` (or `_total`) |

---

## ❓ Frequently Asked Questions (FAQ) & Troubleshooting

### Does this work with both Felicity Solar and Felicity ESS / FSolar apps?
**Yes.** The **Felicity ESS** mobile app, **FSolar** app, and **Shine Felicity Solar** web portal all connect to the same cloud infrastructure. Simply enter your existing app email and password and pick your region (`EU` or `INT`).

### How do I fix Error `1006062` ("Due to an upgrade of the Fsolar server, please update your app")?
Felicity migrated European user accounts to a dedicated EU cloud cluster (`shine-api-eu.felicitysolar.com`). Go to **Settings** → **Devices & Services** → **Felicity Solar & Felicity ESS** → **Configure** (or Reauthenticate) and switch **Server Region** from `International` to **Europe / EU**.

### What if my account gets OpenAPI error `2001528` (no OpenAPI privileges)?
Standard consumer accounts sometimes return code `2001528` on enterprise OpenAPI endpoints. Starting in **v1.2.2+**, this integration **automatically falls back to the Shine Portal control API**, allowing you to still read and modify standard portal-exposed inverter settings (`Work Mode`, `Charge Current`, `SOC limits`, etc.) seamlessly without log spam! Note that `set_eco_rule` (ECO / TOU rule scheduling) requires Felicity OpenAPI access and is not supported over the Shine Portal fallback.

### Why do some individual battery cell voltages (`Cell 1`–`16`) appear as `Unavailable`?
Depending on battery model and datalogger firmware, the cloud may transmit aggregate BMS health (`maxCellVoltage`, `minCellVoltage`, `dV Cells`, `SOC`, `SOH`) without streaming per-cell voltages. Unavailable cells are marked cleanly without polluting your Home Assistant logs.

### How often are sensors updated, and can I customize the polling interval?
Yes! Go to **Settings** → **Devices & Services** → **Felicity Solar & Felicity ESS** → **Configure** to adjust the polling interval between **10 seconds and 600 seconds** (default: `120s`) and toggle remote control entities on or off.

---

## ⭐ Support the Project

If this integration helps you monitor or automate your **Felicity Solar** or **Felicity ESS** installation in Home Assistant:
* ⭐ **Star this repository** on GitHub (it helps other Home Assistant users discover the integration in GitHub and HACS search!).
* 🐛 Report issues, new inverter/battery models, or feature requests on **[GitHub Issues](https://github.com/smilebob/ha-felicity-solar-ess/issues)**.

---

## 📄 License & Credits

Distributed under the **[MIT License](LICENSE)**.

* **Original Creator**: **[Matheus Tavares Trindade](https://github.com/matheustavarestrindade)** ([Original Repository](https://github.com/matheustavarestrindade/felicity_solar_hacs))
* **Smilebob Edition Maintainer**: **[Pierre / @smilebob](https://github.com/smilebob)** — EU/INT regional servers, OpenAPI v2 + Shine Portal bidirectional control fallback, Quad MPPT, 3-phase & plant telemetry, 16-cell BMS diagnostics, and Home Assistant Diagnostics.
* **Contributors & Acknowledgements**: **[Fábio Matavelli (@fabiomatavelli)](https://github.com/fabiomatavelli)** (battery telemetry PR #1), **[viprosite/vue-element-admin-simple](https://github.com/viprosite/vue-element-admin-simple)**, **[johanmeijer/grott](https://github.com/johanmeijer/grott)**, and **Google Antigravity**.
