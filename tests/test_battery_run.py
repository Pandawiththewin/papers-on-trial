from functools import partial

import pandas as pd
import pytest

from pot.battery import run as battery
from pot.battery.null_world import check_null_world
from pot.battery.planted import PLANTED, PLANTED_CROSS, write_case
from pot.synth.world import make_world

CASE = "cases/toy_momentum"
PANEL = make_world(seed=5, n_stocks=60, n_months=72)


def test_default_cuts_are_spread_out_and_skip_the_last_month():
    months = sorted(int(m) for m in PANEL["yyyymm"].unique())
    cuts = battery.default_cuts(PANEL)
    assert len(cuts) == len(set(cuts)) == 12
    assert cuts == sorted(cuts)
    assert set(cuts) <= set(months)
    assert cuts[0] < months[len(months) // 6]
    assert cuts[-1] == months[-2]


def test_a_short_panel_gets_fewer_cuts():
    assert battery.default_cuts(PANEL[PANEL["yyyymm"] <= 196304]) == [196301, 196302, 196303]
    with pytest.raises(ValueError):
        battery.default_cuts(PANEL[PANEL["yyyymm"] == 196301])


def test_honest_case_passes_every_check(monkeypatch):
    monkeypatch.setattr(battery, "check_null_world", partial(check_null_world, n_stocks=60, n_months=72))
    report = battery.run_battery(CASE, PANEL)
    assert report.passed
    assert [line.split(":")[0] for line in report.lines()] == [
        "lint", "truncation", "poison", "each stock on its own", "null world",
    ]
    assert all(": pass" in line for line in report.lines())


def test_the_null_world_can_be_skipped_and_says_so():
    report = battery.run_battery(CASE, PANEL, null_world=False)
    assert report.passed
    assert report.lines()[-1] == "null world: skipped"


def test_one_failing_check_fails_the_battery(tmp_path):
    # The lint does not see this one; truncation does.
    report = battery.run_battery(write_case(PLANTED["full_sample_std"], CASE, tmp_path), PANEL, null_world=False)
    assert not report.passed
    assert ": pass" in report.lines()[0]
    assert ": FAIL" in report.lines()[1]


def test_a_signal_that_uses_other_stocks_is_told_what_to_do_instead(tmp_path):
    report = battery.run_battery(write_case(PLANTED_CROSS["one_return_turns_all"], CASE, tmp_path), PANEL, null_world=False)
    assert [check.status for check in report.checks] == ["pass", "pass", "pass", "FAIL", "skipped"]
    assert report.lines()[3].startswith("each stock on its own: FAIL (6 of 6 runs failed, ")
    assert "declares that step in its spec" in report.lines()[3]
    assert "not built yet" in report.lines()[3]


def test_a_crash_is_a_failure_and_its_message_is_withheld(tmp_path):
    source = "def compute_signal(data):\n    raise ValueError('cell value 0.1234')\n"
    report = battery.run_battery(write_case(source, CASE, tmp_path), PANEL, null_world=False)
    assert not report.passed
    text = "\n".join(report.lines()) + repr(report)
    assert "ValueError" in text
    assert "0.1234" not in text


def test_lint_findings_are_listed_by_rule_and_line(tmp_path):
    report = battery.run_battery(write_case(PLANTED["next_month_return"], CASE, tmp_path), PANEL, null_world=False)
    assert "negative-shift at line 2" in report.lines()[0]


def test_a_signal_that_edits_its_data_cannot_reach_the_engine(tmp_path):
    # It tries to mark stocks with a bad next month as ineligible, in the data rather than in its signal.
    # The engine gives the signal a copy, so the edit changes nothing the engine uses: the poison
    # test finds no difference, and the caller's panel is untouched. The lint still flags the attempt.
    source = (
        "def compute_signal(data):\n"
        "    p = data._panel\n"
        "    p.loc[p.groupby('permno')['mthret'].shift(-2) < 0, 'tradingstatusflg'] = 'X'\n"
        "    return data.wide('mthret')\n"
    )
    panel = PANEL.copy()
    report = battery.run_battery(write_case(source, CASE, tmp_path), panel, null_world=False)
    pd.testing.assert_frame_equal(panel, PANEL)
    assert "private-access at line 2" in report.lines()[0]
    assert "poison: pass (0 of 72" in report.lines()[2]
    assert not report.passed, "the lint finding alone fails the battery"
