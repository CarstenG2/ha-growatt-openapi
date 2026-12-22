"""Battery control: one operating mode plus two power limits, turned into SPH settings.

The modes and the watt limits follow the generic battery plugin of the EOS
Energiezentrale (https://github.com/Akkudoktor-EOS/EOS-Energiezentrale), so the
integration's select and number entities can be mapped there without a custom
plugin. The SPH offers no direct power set point through the official API; each
mode is expressed with the three priority settings it does offer:

- Load first: the discharge stop SOC (mix_load_flast_value_multi).
- Battery first: charge periods with charge power, charge stop SOC and grid charging
  (mix_ac_charge_time_period).
- Grid first: discharge periods with discharge power and discharge stop SOC
  (mix_ac_discharge_time_period).

Mode by mode:

==================  ======================================================================
auto                Load first. All periods off, discharge down to the minimum SOC.
limits              Load first. A discharge limit of 0 W keeps the battery from
                    discharging; any other value allows discharge down to the minimum SOC.
                    Load first has no charge power setting: the charge limit applies in
                    grid_charge only.
block_discharge     Load first with the discharge stop SOC at 100 %: PV still charges the
                    battery, nothing discharges it.
grid_charge         Battery first all day, grid charging on, charge power from the charge
                    limit, up to the maximum SOC. Discharge blocked.
grid_discharge      Grid first all day, discharge power from the discharge limit, down to
                    the minimum SOC.
==================  ======================================================================

No Home Assistant imports.
"""

from __future__ import annotations

from dataclasses import dataclass

from .writes import BY_SERVICE, build_params

MODES = ("auto", "limits", "block_discharge", "grid_charge", "grid_discharge")

LOAD_FIRST = BY_SERVICE["set_discharge_stop_soc"]
BATTERY_FIRST = BY_SERVICE["set_charge_periods"]
GRID_FIRST = BY_SERVICE["set_discharge_periods"]

ALL_DAY = ("00:00", "23:59")
OFF = ("00:00", "00:00")
# Lowest load-first discharge stop SOC an SPH accepts: 5 is refused with
# "[10001] Set Parameter Failure", 10 is accepted.
LOAD_FIRST_MIN_SOC = 10


@dataclass(frozen=True)
class ControlState:
    """What the battery should do. Limits in W, SOC bounds in %."""

    mode: str = "auto"
    charge_w: float = 0
    discharge_w: float = 0
    min_soc: int = 5
    max_soc: int = 100


def percent(watts: float, rated_w: float) -> int:
    """Power in W as % of the rated power; any power above 0 W gives at least 1 %."""
    value = max(0, min(100, round(watts * 100 / rated_w)))
    return 1 if watts > 0 and value == 0 else value


def _periods(first: tuple[str, str] | None) -> dict:
    """Period 1 as given (enabled) or off, periods 2 and 3 off."""
    values = {}
    for n in (1, 2, 3):
        start, end = first if n == 1 and first else OFF
        values |= {f"period{n}_start": start, f"period{n}_end": end,
                   f"period{n}_enabled": n == 1 and first is not None}
    return values


def plan(state: ControlState, rated_w: float) -> list[tuple[str, list[str]]]:
    """The three SPH writes (type id, param1..n) that put the inverter into ``state``."""
    if state.mode not in MODES:
        raise ValueError(f"unknown battery mode {state.mode!r}")
    mode = state.mode
    keeps_charge = mode in ("block_discharge", "grid_charge") or (
        mode == "limits" and state.discharge_w <= 0
    )
    load_first = {"soc": 100 if keeps_charge else max(state.min_soc, LOAD_FIRST_MIN_SOC)}
    battery_first = {
        "charge_power": percent(state.charge_w, rated_w) if mode == "grid_charge" else 100,
        "charge_stop_soc": state.max_soc,
        "grid_charge": mode == "grid_charge",
        **_periods(ALL_DAY if mode == "grid_charge" else None),
    }
    grid_first = {
        "discharge_power": percent(state.discharge_w, rated_w) if mode == "grid_discharge" else 100,
        "discharge_stop_soc": state.min_soc,
        **_periods(ALL_DAY if mode == "grid_discharge" else None),
    }
    return [
        (setting.type_id, build_params(setting, values))
        for setting, values in (
            (BATTERY_FIRST, battery_first),
            (GRID_FIRST, grid_first),
            (LOAD_FIRST, load_first),
        )
    ]


def inverter_mode(settings: dict) -> str | None:
    """The mode the last settings read shows, None before the first read.

    ``limits`` and ``auto`` look the same on the inverter; both read as ``auto``.
    """
    if not settings:
        return None
    if str(settings.get("forcedDischargeStopSwitch1")) == "1":
        return "grid_discharge"
    if str(settings.get("forcedChargeStopSwitch1")) == "1" and str(settings.get("acChargeEnable")) == "1":
        return "grid_charge"
    if str(settings.get("loadFirstStopSocSet")) in ("100", "100.0"):
        return "block_discharge"
    return "auto"
