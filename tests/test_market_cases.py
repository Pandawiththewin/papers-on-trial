"""The two made-up example cases, end to end: weights, planted sizes, and the existing verdict."""

import numpy as np
import pandas as pd
import pytest

from pot.battery.planted import write_case
from pot.market.activity import position_change_screen
from pot.market.api import trading_day_from_month_end, trading_day_of_month
from pot.market.data import MarketData, cut_after
from pot.market.judge import market_strategy_stats
from pot.market.rules import load_market_rules
from pot.market.runner import run_market_case
from pot.market.spec import load_market_spec
from pot.stats.params import load_params
from pot.stats.verdict import FADED, NEVER_WORKED, STILL_WORKS, judge, label
from pot.synth.market import DAILY_SD, TURN_PREMIUM, make_market

CASES = {"cases/toy_turn_of_month": "turn_of_month", "cases/toy_trend": "trend"}
RULES = load_market_rules()
PARAMS = load_params()


def spec_of(case):
    return load_market_spec(case + "/spec.yaml")


def market_for(case, **settings):
    return make_market(1, 1960, 1999, frequency=spec_of(case).calendar, **settings)


def verdict_in(case, data):
    (verdict,) = judge([market_strategy_stats(spec_of(case), run_market_case(case, data), PARAMS)], PARAMS)
    return verdict


def test_the_turn_of_month_case_holds_the_market_on_its_four_days():
    data = market_for("cases/toy_turn_of_month")
    held = run_market_case("cases/toy_turn_of_month", data).periods["held"]
    turn = (trading_day_of_month(data) <= 3) | (trading_day_from_month_end(data) == 1)
    assert held.equals(turn[held.index].astype(float).rename("held"))


def test_the_turn_of_month_case_recovers_the_planted_premium():
    data = market_for("cases/toy_turn_of_month", effect="turn_of_month")
    periods = run_market_case("cases/toy_turn_of_month", data).periods
    inside = periods.loc[periods["held"] == 1, "market"]
    assert inside.mean() == pytest.approx(TURN_PREMIUM, abs=3 * DAILY_SD / np.sqrt(len(inside)))


def test_the_trend_case_compares_the_index_with_its_ten_month_average():
    data = market_for("cases/toy_trend", effect="trend")
    held = run_market_case("cases/toy_trend", data).periods["held"]
    level = np.cumprod(1 + data.series("mkt") + data.series("rf")).to_numpy()
    # The first average needs ten months, and its weight is held in the eleventh.
    assert held.index[0] == data.calendar[10]
    assert held.tolist() == [float(level[t - 1] > level[t - 10 : t].mean()) for t in range(10, len(level))]


@pytest.mark.parametrize("case", CASES)
def test_a_lasting_effect_is_judged_still_works(case):
    data = market_for(case, effect=CASES[case])
    verdict = verdict_in(case, data)
    assert verdict.outcome == STILL_WORKS
    assert label(verdict).endswith("(before costs)")


@pytest.mark.parametrize("case", CASES)
def test_an_effect_that_ends_with_the_sample_is_judged_faded(case):
    data = market_for(case, effect=CASES[case], effect_until=spec_of(case).sample_end_year)
    assert verdict_in(case, data).outcome == FADED


@pytest.mark.parametrize("case", CASES)
def test_nothing_planted_is_judged_never_worked(case):
    assert verdict_in(case, market_for(case)).outcome == NEVER_WORKED


def test_the_screen_passes_a_monthly_rule_and_can_stop_a_slow_one():
    counts = {}
    for case, effect in CASES.items():
        run = run_market_case(case, market_for(case, effect=effect))
        counts[case] = position_change_screen(spec_of(case), run, RULES, PARAMS)
    # 1977 to 1999 is 276 months, each with one sale (after the third day) and one purchase (on the last day).
    assert counts["cases/toy_turn_of_month"].count == 2 * 276
    assert counts["cases/toy_turn_of_month"].passed
    # The planted trend flips about once a year, and the rule follows it: 11 changes in 23 years are too few.
    assert counts["cases/toy_trend"].count == 11
    assert not counts["cases/toy_trend"].passed


def run_source(source, tmp_path, data):
    return run_market_case(write_case(source, "cases/toy_turn_of_month", tmp_path), data)


@pytest.mark.parametrize(
    "body, message",
    [
        ("return data.series('mkt').to_numpy()", "a pandas Series"),
        ("return data.series('mkt').iloc[1:]", "one weight per calendar date"),
        ("return data.series('mkt') / 0", "infinite"),
        ("return data.series('mkt').astype(str)", "not numbers"),
    ],
)
def test_malformed_weights_are_refused(tmp_path, body, message):
    source = f"def compute_weights(data):\n    {body}\n"
    with pytest.raises(ValueError, match=message):
        run_source(source, tmp_path, make_market(1, 1964, 1977))


def test_true_and_false_are_one_and_zero(tmp_path):
    run = run_source("def compute_weights(data):\n    return data.series('mkt') > 0\n", tmp_path, make_market(1, 1964, 1977))
    assert set(run.periods["held"]) == {0.0, 1.0}


def test_a_case_cannot_change_the_market_it_is_judged_on(tmp_path):
    source = "def compute_weights(data):\n    x = data.series('mkt')\n    x[:] = 1.0\n    return x\n"
    data = make_market(1, 1964, 1977)
    run = run_source(source, tmp_path, data)
    assert run.periods["market"].equals(data.series("mkt")[run.periods.index].rename("market"))


def test_part_months_are_refused(tmp_path):
    data = make_market(1, 1964, 1977)
    table = pd.DataFrame({"mkt": data.series("mkt")}).iloc[10:]
    with pytest.raises(ValueError, match="first month"):
        run_market_case("cases/toy_turn_of_month", MarketData(table, "daily"))


def test_a_cut_series_simply_ends_earlier():
    data = market_for("cases/toy_turn_of_month")
    run = run_market_case("cases/toy_turn_of_month", cut_after(data, "1980-06-30"))
    assert run.periods.index[-1] == pd.Timestamp("1980-06-30")
    assert run.monthly["yyyymm"].iloc[-1] == 198006
