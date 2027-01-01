"""Every planted look-ahead bug must be caught; the honest cases must not be."""

import math
from functools import cache
from pathlib import Path

import pytest

from pot.market import battery, engine, runner
from pot.market.battery import (
    NullMarketReport, check_frozen, check_null_market, check_poison, check_truncation, default_cuts, lint_market_source,
    null_premiums, run_market_battery,
)
from pot.market.planted import HONEST, PLANTED, USUALLY_LONG, write_market_case
from pot.market.spec import load_market_spec
from pot.synth.market import make_market

TOYS = {
    name: f"cases/{name}" for name in ("toy_turn_of_month", "toy_trend", "toy_scaled_factor", "toy_stock_bond")
}
CHECKS = ("lint", "truncation", "poison", "frozen", "null_market")
INPUTS = {"predictors": ("dy",), "missing_share": 0.3, "events": ("fomc",), "returns": ("bond", "fac")}
DAILY = make_market(1, 1964, 1980, **INPUTS)
MONTHLY = make_market(1, 1960, 1980, frequency="monthly", returns=("bond",))

# Which checks catch which bug. If a change to a check or to the made-up market moves an entry, look at why.
CAUGHT_BY = {
    "tomorrows_return": {"lint", "truncation", "poison", "null_market"},
    "full_sample_mean": {"truncation", "poison", "frozen"},
    "full_sample_std": {"truncation", "poison", "frozen"},
    "centred_average": {"lint", "truncation", "poison", "frozen", "null_market"},
    "average_weight_of_all_years": {"truncation", "poison", "frozen"},
    "threshold_of_all_years": {"truncation", "poison", "frozen"},
    "back_fill": {"lint", "truncation", "poison", "frozen"},
    "interpolate": {"lint", "truncation", "poison", "frozen"},
}
# No look-ahead in these: one honest rule that is usually in the market, judged in three ways.
USUALLY_LONG_CAUGHT_BY = {"excess": {"null_market"}, "timing": set(), "alpha": set()}


def reports(case, data):
    return {
        "lint": lint_market_source(Path(case, "signal.py").read_text(encoding="utf-8")),
        "truncation": check_truncation(case, data),
        "poison": check_poison(case, data),
        "frozen": check_frozen(case, data),
        "null_market": check_null_market(case),
    }


def failed(found):
    return {check for check in CHECKS if not found[check].passed}


@pytest.fixture(scope="module")
def caught(tmp_path_factory):
    """For each signal, the set of checks that fail it."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(battery, "make_market", cache(make_market))  # the same 30 markets serve every signal
        cases = {
            name: write_market_case(source, tmp_path_factory.mktemp(name))
            for name, source in {**HONEST, **PLANTED}.items()
        }
        for judged in USUALLY_LONG_CAUGHT_BY:
            cases[judged] = write_market_case(USUALLY_LONG, tmp_path_factory.mktemp(judged), judged=judged)
        return {name: failed(reports(case, DAILY)) for name, case in cases.items()}


@pytest.mark.parametrize("bug", PLANTED)
def test_catch_matrix(caught, bug):
    assert caught[bug] == CAUGHT_BY[bug]


@pytest.mark.parametrize("judged", USUALLY_LONG_CAUGHT_BY)
def test_a_usually_long_rule_passes_unless_it_is_judged_on_excess(caught, judged):
    assert caught[judged] == USUALLY_LONG_CAUGHT_BY[judged]


@pytest.mark.parametrize("bug", PLANTED)
def test_planted_bug_is_caught_by_truncation_and_poison(caught, bug):
    assert {"truncation", "poison"} <= caught[bug]


@pytest.mark.parametrize("signal", HONEST)
def test_honest_signals_are_caught_by_nothing(caught, signal):
    assert caught[signal] == set()


@pytest.mark.parametrize(
    "case, data",
    [
        (TOYS["toy_turn_of_month"], DAILY),
        (TOYS["toy_trend"], MONTHLY),
        (TOYS["toy_scaled_factor"], DAILY),
        (TOYS["toy_stock_bond"], MONTHLY),
    ],
)
def test_the_toy_cases_pass_everything(case, data):
    report = run_market_battery(case, data)
    assert report.passed
    assert [line.split(":")[0] for line in report.lines()] == ["lint", "truncation", "poison", "frozen", "null market"]
    assert all(": pass" in line for line in report.lines())


def test_an_engine_that_fits_its_constants_on_all_years_is_caught(monkeypatch):
    honest = engine.own_year_constants
    monkeypatch.setattr(engine, "own_year_constants", lambda held, strategy, benchmark, own: honest(held, strategy, benchmark, own | True))
    assert failed(reports(TOYS["toy_trend"], MONTHLY)) == {"frozen"}


def test_an_engine_that_pays_today_for_todays_weight_is_caught(monkeypatch):
    honest = engine.run_weights
    monkeypatch.setattr(runner, "run_weights", lambda spec, weights, returns: honest(spec, weights.shift(-1), returns))
    assert failed(reports(TOYS["toy_trend"], MONTHLY)) == {"null_market"}


def test_default_cuts_are_spread_out_and_skip_the_last_date():
    cuts = default_cuts(DAILY.calendar, 60)
    assert len(cuts) == len(set(cuts)) == 60
    assert cuts == sorted(cuts)
    assert cuts[-1] == DAILY.calendar[-2]
    assert default_cuts(DAILY.calendar[:3], 60) == list(DAILY.calendar[:2])
    with pytest.raises(ValueError):
        default_cuts(DAILY.calendar[:1], 60)


@pytest.mark.parametrize("check", [check_truncation, check_poison])
def test_no_cuts_and_empty_cuts_are_errors(check):
    with pytest.raises(ValueError, match="no cut"):
        check(TOYS["toy_turn_of_month"], DAILY, [])
    with pytest.raises(ValueError, match="before the last"):
        check(TOYS["toy_turn_of_month"], DAILY, [DAILY.calendar[-1]])


@pytest.mark.parametrize("check", [check_truncation, check_poison])
def test_a_case_with_no_weights_proves_nothing(check, tmp_path):
    case = write_market_case("def compute_weights(data):\n    return data.series('mkt') * float('nan')\n", tmp_path)
    assert not check(case, DAILY).passed


def test_a_case_that_stops_deciding_when_data_is_cut_is_caught(tmp_path):
    source = "def compute_weights(data):\n    x = data.series('mkt')\n    return x if x.notna().iloc[len(x) - 1] else x * float('nan')\n"
    report = check_truncation(write_market_case(source, tmp_path), DAILY)
    assert report.cuts_failed == report.cuts_checked == 60


def test_the_frozen_check_needs_years_after_the_sample():
    with pytest.raises(ValueError, match="after the paper's own years"):
        check_frozen(TOYS["toy_turn_of_month"], make_market(1, 1960, 1975))


def test_the_null_market_runs_with_and_without_a_premium():
    report = check_null_market(TOYS["toy_turn_of_month"])
    assert report.seeds == 30
    assert report.bound == pytest.approx(3 / math.sqrt(30))
    assert report.mean_t != report.mean_t_with_premium
    assert report.passed


@pytest.mark.parametrize(
    "without, with_premium, passed",
    [(1.0, -1.0, True), (-1.01, 0.0, False), (0.0, 1.01, False), (math.nan, 0.0, False), (0.0, math.nan, False)],
)
def test_both_runs_must_stay_inside_the_bound(without, with_premium, passed):
    assert NullMarketReport(9, without, with_premium, 3.0).passed is passed


def premiums_for(tmp_path, traded, benchmark):
    case = write_market_case(USUALLY_LONG, tmp_path, traded=traded, benchmark=benchmark)
    return null_premiums(load_market_spec(case / "spec.yaml"), 0.0003)


def test_one_series_that_is_its_own_benchmark_earns_the_premium(tmp_path):
    assert premiums_for(tmp_path, "fac", "fac") == {"fac": pytest.approx(0.0003)}


def test_a_mix_earns_the_premium_and_explains_what_each_part_earns(tmp_path):
    # Equal, unrelated series: the slope of each on the mix is its weight over 0.6^2 + 0.4^2 = 0.52.
    premiums = premiums_for(tmp_path, "[fac, bond]", "{fac: 0.6, bond: 0.4}")
    assert premiums == {"fac": pytest.approx(0.0003 * 0.6 / 0.52), "bond": pytest.approx(0.0003 * 0.4 / 0.52)}
    assert 0.6 * premiums["fac"] + 0.4 * premiums["bond"] == pytest.approx(0.0003)


def test_a_traded_series_outside_the_benchmark_earns_the_full_premium(tmp_path):
    assert premiums_for(tmp_path, "[fac, bond]", "fac") == {"fac": pytest.approx(0.0003), "bond": 0.0003}


def test_a_factor_judged_against_the_wrong_benchmark_fails(tmp_path):
    for benchmark, passed in (("fac", True), ("bond", False)):
        case = write_market_case(USUALLY_LONG, tmp_path / benchmark, judged="alpha", traded="fac", benchmark=benchmark)
        assert check_null_market(case).passed is passed


def test_a_plain_mix_has_no_skill_and_equal_premiums_would_say_it_has(tmp_path, monkeypatch):
    source = (
        "import pandas as pd\n\n\ndef compute_weights(data):\n    half = data.series('fac') * 0 + 0.5\n"
        "    return pd.DataFrame({'fac': half, 'bond': half})\n"
    )
    mix = {"traded": "[fac, bond]", "benchmark": "{fac: 0.6, bond: 0.4}"}
    case = write_market_case(source, tmp_path, judged="alpha", **mix)
    assert check_null_market(case).passed
    monkeypatch.setattr(battery, "null_premiums", lambda spec, daily: {"fac": daily, "bond": daily})
    assert not check_null_market(case).passed


def test_a_peek_in_one_of_two_traded_series_is_caught(tmp_path):
    source = (
        "import pandas as pd\n\n\ndef compute_weights(data):\n    x = data.series('bond')\n"
        "    return pd.DataFrame({'fac': x * 0 + 1, 'bond': (x.shift(-1) > 0).astype(float)})\n"
    )
    case = write_market_case(source, tmp_path, traded="[fac, bond]", benchmark="{fac: 0.6, bond: 0.4}")
    assert failed(reports(case, DAILY)) >= {"truncation", "poison", "null_market"}


@pytest.mark.parametrize(
    "source, rules",
    [
        ("from pot.market.api import day_of_week\nimport numpy as np\nimport pandas as pd\n", set()),
        ("def f(x):\n    return x.mean(axis=1)\n", set()),  # an average over predictors is fine here
        ("from pot.api import cumulative_return\n", {"import"}),
        ("from pot.market.data import cut_after\n", {"import"}),
        ("import pot.market.api\n", {"import"}),
        ("from pot.market.api import os\n", {"import"}),
        ("from pot.market.api import *\n", {"import"}),
        ("import scipy\n", {"import"}),
        ("from pot.market.api import day_of_week; import scipy\n", {"import"}),
        ("def f(x):\n    return x.shift(-1)\n", {"negative-shift"}),
        ("def f(data):\n    return data._table\n", {"private-access"}),
    ],
)
def test_lint_allows_the_market_helpers_and_nothing_else(source, rules):
    assert {finding.rule for finding in lint_market_source(source).findings} == rules


def test_a_crash_is_a_failure_and_its_message_is_withheld(tmp_path):
    case = write_market_case("def compute_weights(data):\n    raise ValueError('secret 0.0123')\n", tmp_path)
    report = run_market_battery(case, DAILY, null_market=False)
    assert not report.passed
    assert "secret" not in " ".join(report.lines())
    assert report.lines()[1] == "truncation: FAIL (stopped by ValueError)"
    assert report.lines()[-1] == "null market: skipped"


def test_a_peek_past_the_engines_lag_is_caught(tmp_path):
    source = "def compute_weights(data):\n    return data.series('dy').ffill().shift(-1).fillna(0.0)\n"
    case = write_market_case(source, tmp_path)
    spec = case / "spec.yaml"
    lagged = spec.read_text(encoding="utf-8").replace("{name: dy, lag: 0}", "{name: dy, lag: 30}")
    spec.write_text(lagged, encoding="utf-8")
    # One day too early is look-ahead even though the value itself is 29 days old by then.
    assert not check_truncation(case, DAILY).passed
    assert not check_poison(case, DAILY).passed
