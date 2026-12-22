"""Tests for the battery mode translation into SPH settings."""

import pytest

from gw import control
from gw.control import ControlState

RATED = 10000


def _writes(**state):
    return dict(control.plan(ControlState(**state), RATED))


def test_auto_turns_every_period_off_and_discharges_to_the_minimum():
    w = _writes(mode="auto", min_soc=5, max_soc=95)
    assert w["mix_load_flast_value_multi"] == ["10"]
    assert w["mix_ac_charge_time_period"] == ["100", "95", "0",
                                              "00", "00", "00", "00", "0",
                                              "00", "00", "00", "00", "0",
                                              "00", "00", "00", "00", "0"]
    assert w["mix_ac_discharge_time_period"][:2] == ["100", "5"]
    assert w["mix_ac_discharge_time_period"][6] == "0"


def test_block_discharge_holds_the_charge():
    assert _writes(mode="block_discharge")["mix_load_flast_value_multi"] == ["100"]


@pytest.mark.parametrize(("discharge_w", "stop"), [(0, "100"), (2500, "10")])
def test_limits_block_discharge_only_at_zero_watts(discharge_w, stop):
    w = _writes(mode="limits", discharge_w=discharge_w, min_soc=5)
    assert w["mix_load_flast_value_multi"] == [stop]


def test_grid_charge_opens_an_all_day_window_with_grid_charging():
    w = _writes(mode="grid_charge", charge_w=3000, max_soc=90)
    assert w["mix_ac_charge_time_period"][:8] == ["30", "90", "1", "00", "00", "23", "59", "1"]
    assert w["mix_ac_charge_time_period"][12] == "0"
    assert w["mix_load_flast_value_multi"] == ["100"]


def test_grid_discharge_opens_an_all_day_window():
    w = _writes(mode="grid_discharge", discharge_w=5000, min_soc=20)
    assert w["mix_ac_discharge_time_period"][:7] == ["50", "20", "00", "00", "23", "59", "1"]
    assert w["mix_ac_charge_time_period"][2] == "0"


@pytest.mark.parametrize(("watts", "pct"), [(0, 0), (10, 1), (4949, 49), (12000, 100)])
def test_percent_of_rated_power(watts, pct):
    assert control.percent(watts, RATED) == pct


def test_unknown_mode_is_refused():
    with pytest.raises(ValueError):
        control.plan(ControlState(mode="boost"), RATED)


@pytest.mark.parametrize(("settings", "mode"), [
    ({}, None),
    ({"forcedDischargeStopSwitch1": "1"}, "grid_discharge"),
    ({"forcedChargeStopSwitch1": "1", "acChargeEnable": "1"}, "grid_charge"),
    ({"loadFirstStopSocSet": "100"}, "block_discharge"),
    ({"loadFirstStopSocSet": "5", "acChargeEnable": "0"}, "auto"),
])
def test_inverter_mode_from_settings(settings, mode):
    assert control.inverter_mode(settings) == mode


def test_load_first_stop_soc_never_below_inverter_minimum():
    writes = dict(control.plan(ControlState(mode="auto", min_soc=5), 10000))
    assert writes["mix_load_flast_value_multi"][0] == "10"
    writes = dict(control.plan(ControlState(mode="auto", min_soc=20), 10000))
    assert writes["mix_load_flast_value_multi"][0] == "20"
