# Growatt OpenAPI for Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz)
[![Release](https://img.shields.io/github/v/release/CarstenG2/ha-growatt-openapi?label=Release&color=blue)](https://github.com/CarstenG2/ha-growatt-openapi/releases/latest)
[![Validate](https://github.com/CarstenG2/ha-growatt-openapi/actions/workflows/validate.yml/badge.svg)](https://github.com/CarstenG2/ha-growatt-openapi/actions/workflows/validate.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**424 values to read, 15 settings to write, every SPH command of the official Growatt API.**
It might be the most complete Growatt integration for Home Assistant.

Growatt OpenAPI connects Growatt SPH hybrid inverters through the **official Growatt OpenAPI**,
with nothing more than your Growatt username and password. It fetches the API token itself,
renews it only when Growatt really rejects it, and falls back to the Growatt web portal so
your sensors keep working when the API does not.

## What makes it different

| | Growatt OpenAPI |
|---|---|
| Live values | all **224** fields of the official live data (`mix_last_data`) as sensors |
| Settings | all **200** fields of the inverter settings (`mix_data_info`) as diagnostic sensors |
| Writing | all **15** SPH setting types of the official API as actions, plus a raw write for any type |
| Raw API access | read a single parameter from the inverter, 5-minute history of up to 7 days, alarm records |
| API token | obtained automatically from your login, no copying of tokens |
| Token renewal | only when Growatt answers "no privilege"; never on timeouts, outages or rate limits |
| Fallback | automatic switch to the Growatt web portal if the API is unusable, automatic return |
| Portal values | the portal's own daily figures (grid import, export, system output) computed exactly from the API counters |
| Battery management | BMS charge/discharge current limit, battery current, temperatures, cell voltages, cycles, SOH |
| Energy management | battery mode select and power limits for [Akkudoktor EOS](https://github.com/Akkudoktor-EOS/EOS) through the [EOS Energiezentrale](https://github.com/Akkudoktor-EOS/EOS-Energiezentrale), see [Battery control and Akkudoktor EOS](#battery-control-and-akkudoktor-eos) |
| Documentation | every field, every setting and every allowed value explained, with its source |

The core Home Assistant integration `growatt_server` offers, according to its documentation,
charge power, charge stop SOC, discharge power, discharge stop SOC, an AC charge switch and
time segment actions for token users. Growatt OpenAPI covers every setting type the official API
documents for SPH inverters.

## Supported devices

Growatt SPH hybrid inverters ("mix", device type 5 in the Growatt API) with a
Growatt datalogger (ShineWiFi, ShineLAN) and an account on `server.growatt.com`.
According to the [official Growatt device type table](https://www.showdoc.com.cn/262556420217021/11038523729597006),
these series use the SPH API:

- SPH 3000-6000 (SPH 3000, 3600, 4000, 4600, 5000, 6000)
- SPH 3000-6000TL BL-UP
- SPH 10000TL-X
- SPH 4000-10000TL3 BH
- SPH 4000-10000TL3 BH-UP
- SPH 3000-6000TL BL-US

Other Growatt series (SPA, MIN, MAX, MIC, MOD, MID, WIT, SPF) use other API
endpoints and are not supported.

## Installation

### HACS

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=CarstenG2&repository=ha-growatt-openapi&category=integration)

1. **HACS** -> menu -> **Custom repositories**
2. Add `https://github.com/CarstenG2/ha-growatt-openapi`, type **Integration**
3. Search for **Growatt OpenAPI** -> **Download**
4. Restart Home Assistant

### Manual

1. Copy `custom_components/growatt_web` from the [latest release](https://github.com/CarstenG2/ha-growatt-openapi/releases/latest) into `config/custom_components/`
2. Restart Home Assistant

## Setup

**Settings** -> **Devices & services** -> **Add integration** -> **Growatt OpenAPI**, then enter the
username and password of your Growatt account (`server.growatt.com`). The integration finds
the inverter, reads the API token and starts polling. Credentials and token are kept in Home
Assistant's config entry storage, like for any other integration.

### Options

**Growatt OpenAPI** -> **Configure** sets the poll intervals and the repeated reports:

| Option | Default | Range |
|---|---|---|
| Live data | 10 minutes | 5-60 minutes |
| Settings | 60 minutes | 30 minutes - 24 hours |
| Report the last values again every 30 seconds | off | on/off |

The settings are also read again after every write. Saving the options reloads the integration.

**Repeated reports:** the EOS Energiezentrale rejects a grid power value 45 seconds and a house
or battery value 120 seconds after its last report, which is shorter than any possible poll
interval. With this option the integration reports the last values to Home Assistant again every
30 seconds, without an extra request to Growatt. After a failed poll the sensors are unavailable
as usual. A repeated value can be several minutes old although its report time is recent;
`lastUpdateTime` shows its real age. Keep that in mind when a controller acts on these values.

## Entities

- **Enabled after setup:** the 26 most important live values (PV, battery, grid, load powers
  and energies, battery management current and temperature), signed battery and grid power,
  the battery control entities, the portal's daily figures, the datalogger time and the time
  of the last successful poll.
- **Disabled after setup:** every other live value and all settings. Enable the ones you need
  under **Settings** -> **Devices & services** -> **Growatt OpenAPI** -> **Entities**.
- Entity names are the official API field names, so every value can be looked up in the
  [Growatt OpenAPI documentation](https://www.showdoc.com.cn/262556420217021).

Full list with meaning, unit, source and allowed values: [docs/attributes.md](docs/attributes.md).

## Battery control and Akkudoktor EOS

The integration controls the battery with one select and four numbers, built to match the
generic battery plugin of the [EOS Energiezentrale](https://github.com/Akkudoktor-EOS/EOS-Energiezentrale),
the Home Assistant integration of the [Akkudoktor EOS](https://github.com/Akkudoktor-EOS/EOS)
energy optimizer. EOS plans when the battery charges and discharges; the Energiezentrale carries
the plan out through these entities. No custom plugin is needed.

| Entity | Meaning |
|---|---|
| `select` Battery mode | `auto`, `limits`, `block_discharge`, `grid_charge`, `grid_discharge` |
| `number` Battery charge limit | W, 0 to the rated power (`pmax`) |
| `number` Battery discharge limit | W, 0 to the rated power (`pmax`) |
| `number` Battery minimum SOC | %, floor for discharging |
| `number` Battery maximum SOC | %, ceiling for grid charging |
| `sensor` Battery power | kW, positive while charging |
| `sensor` Grid power | kW, positive while importing |

The official API offers no direct power set point for SPH inverters, so each mode is written
as the priority settings it does offer:

| Mode | Inverter settings |
|---|---|
| `auto` | Load first, all charge and discharge periods off, discharge down to the minimum SOC (at least 10 %, the lowest load-first stop SOC an SPH accepts) |
| `limits` | Load first; a discharge limit of 0 W keeps the battery from discharging. Load first has no charge power setting, so the charge limit applies in `grid_charge` only |
| `block_discharge` | Load first with the discharge stop SOC at 100 %: PV still charges, nothing discharges |
| `grid_charge` | Battery first all day, grid charging on, charge power from the charge limit, up to the maximum SOC |
| `grid_discharge` | Grid first all day, discharge power from the discharge limit, down to the minimum SOC |

The select shows a new mode only after Growatt accepted the write; a failed write keeps the old
mode and shows the error in the attribute `last_error`. Only settings that changed are written.
A limit change is written about three seconds later, or together with a mode change that follows
it. The attribute `inverter_mode` shows the mode the last settings read reports.

**Setup in the EOS Energiezentrale:** add the battery as **Other manufacturer (via Home
Assistant)**, choose the control type with mode and charge/discharge limits, and map the
entities above. The mode names are the Energiezentrale's own, so its default mode mapping fits.
Enable forced grid export in the Energiezentrale only if `grid_discharge` is wanted.

## Actions

| Action | What it sets |
|---|---|
| `growatt_web.set_charge_periods` | battery first: charge power, charge stop SOC, grid charging, 3 time periods |
| `growatt_web.set_discharge_periods` | grid first: discharge power, discharge stop SOC, 3 time periods |
| `growatt_web.set_discharge_stop_soc` | discharge stop SOC |
| `growatt_web.set_export_limit` | anti-backflow (export limit) on/off and power |
| `growatt_web.set_single_phase_export_limit` | single-phase anti-backflow on/off |
| `growatt_web.set_inverter_on_off` | inverter on/off |
| `growatt_web.set_off_grid_enable` | off-grid (backup) operation on/off |
| `growatt_web.set_off_grid_frequency` | off-grid frequency 50/60 Hz |
| `growatt_web.set_off_grid_voltage` | off-grid voltage 230/208/240 V |
| `growatt_web.set_load_first_output` | load first: three-phase sum or single-phase output |
| `growatt_web.set_grid_voltage_high` | upper limit of the mains voltage |
| `growatt_web.set_grid_voltage_low` | lower limit of the mains voltage |
| `growatt_web.set_reactive_power_rate` | reactive power setting |
| `growatt_web.set_power_factor` | power factor |
| `growatt_web.set_time` | inverter time |
| `growatt_web.write_parameter` | any setting type with raw parameters |
| `growatt_web.read_parameter` | reads one setting directly from the inverter (response) |
| `growatt_web.get_history` | 5-minute data sets of up to 7 days (response) |
| `growatt_web.get_alarms` | alarm records (response) |

Parameters, ranges, enum values and an example: [docs/actions.md](docs/actions.md). Types,
parameters and value ranges follow the official
[SPH parameter settings](https://www.showdoc.com.cn/262556420217021/6129761750718760) page.
Actions need the official API; while the integration runs on the portal fallback they fail
with an error message.

## How it works

- **Polling:** one live data request (`mix_last_data`) per live interval, default every 10
  minutes; the settings (`mix_data_info`) per settings interval, default every 60 minutes, and
  again after a write. Each request returns all fields of its endpoint. Growatt allows one
  request per endpoint every 5 minutes, and the datalogger uploads new values every 5 minutes,
  so 5 minutes is the shortest interval.
- **Token:** read through a portal login at setup and stored in the config entry. In normal
  operation there is no portal login at all.
- **Dead token:** only a valid Growatt answer "no privilege" (error 10011) or an empty plant
  list counts. Then the integration reads the current token through the portal; if it is the
  same dead token, it generates a new one. Network errors, timeouts and the rate limit
  (error 10012) never trigger this.
- **Fallback:** if even a new token does not work, the values come from the web portal until
  a working token appears. Failed attempts wait 5, 10, 20, 40 minutes, then once per hour.
- **Failed poll:** all sensors become unavailable until the next successful poll; no extra
  retries. `Last successful poll` keeps its time.
- **Stale data:** `lastUpdateTime` is the time the datalogger last reported to Growatt. If it
  stops advancing while polls succeed, Growatt is returning old values.

## Portal daily figures

The Growatt portal shows some daily values the API does not deliver. Growatt OpenAPI computes
them from the API counters exactly like the portal (checked against the portal three times):

| Entity | Meaning | Computed as |
|---|---|---|
| `eCharge` | system output today | `esystemtoday` |
| `eAcCharge` | export today, portal value | `esystemtoday - eselftoday` |
| `etouser` | grid import today, portal value | `elocalLoadToday - eselftoday` |
| `gridPowerToday` | grid import today | `elocalLoadToday - eselftoday` |
| `gridPowerTotal` | grid import, lifetime | `elocalLoadTotal - eselftotal` |
| `elocalLoad` | load consumption today | `elocalLoadToday` |

## Troubleshooting

Enable debug logging:

```yaml
logger:
  logs:
    custom_components.growatt_web: debug
```

Then reload the integration and check **Settings** -> **System** -> **Logs**. Every portal login
and every write is logged at info level. Please include the log and your inverter model when
you [open an issue](https://github.com/CarstenG2/ha-growatt-openapi/issues).

## Development

```
pip install aiohttp pytest pytest-asyncio
pytest -o asyncio_mode=auto tests            # clients, token handling, setting types

pip install pytest-homeassistant-custom-component
python -m pytest -o asyncio_mode=auto tests_ha         # setup, entities and actions in Home Assistant
```

`custom_components/growatt_web/catalog.py`, `docs/attributes.md`, `services.yaml` and
`docs/actions.md` are generated by the scripts in `tools/`.

## License

MIT, see [LICENSE](LICENSE). Not affiliated with Growatt.
