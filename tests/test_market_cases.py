"""The made-up example cases, end to end: weights, planted sizes, and the existing verdict."""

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

CASES = {
    "cases/toy_turn_of_month": "turn_of_month",
    "cases/toy_trend": "trend",
    "cases/toy_scaled_factor": "volatility",
    "cases/toy_stock_bond": "trend",
}
RULES = load_market_rules()
PARAMS = load_params()


def spec_of(case):
    return load_market_spec(case + "/spec.yaml")


def market_for(case, **settings):
    return make_market(1, 1960, 1999, frequency=spec_of(case).calendar, returns=("bond", "fac"), **settings)


def verdict_in(case, data):
    (verdict,) = judge([market_strategy_stats(spec_of(case), run_market_case(case, data), PARAMS)], PARAMS)
    return verdict


def test_the_turn_of_month_case_holds_the_market_on_its_four_days():
    data = market_for("cases/toy_turn_of_month")
    held = run_market_case("cases/toy_turn_of_month", data).held["mkt"]
    turn = (trading_day_of_month(data) <= 3) | (trading_day_from_month_end(data) == 1)
    assert held.equals(turn[held.index].astype(float).rename("mkt"))


def test_the_turn_of_month_case_recovers_the_planted_premium():
    data = market_for("cases/toy_turn_of_month", effect="turn_of_month")
    run = run_market_case("cases/toy_turn_of_month", data)
    inside = run.periods.loc[run.held["mkt"] == 1, "benchmark"]
    assert inside.mean() == pytest.approx(TURN_PREMIUM, abs=3 * DAILY_SD / np.sqrt(len(inside)))


def test_the_trend_case_compares_the_index_with_its_ten_month_average():
    data = market_for("cases/toy_trend", effect="trend")
    held = run_market_case("cases/toy_trend", data).held["mkt"]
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
    assert set(run.held["mkt"]) == {0.0, 1.0}


def test_a_case_cannot_change_the_market_it_is_judged_on(tmp_path):
    source = "def compute_weights(data):\n    x = data.series('mkt')\n    x[:] = 1.0\n    return x\n"
    data = make_market(1, 1964, 1977)
    run = run_source(source, tmp_path, data)
    assert run.periods["benchmark"].equals(data.series("mkt")[run.periods.index].rename("benchmark"))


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


def test_the_scaled_factor_case_holds_the_inverse_of_last_months_variance():
    data = market_for("cases/toy_scaled_factor", effect="volatility")
    held = run_market_case("cases/toy_scaled_factor", data).held["fac"]
    factor = data.series("fac")
    for month in ("1965-03", "1980-07"):
        known = factor[: pd.Timestamp(month + "-01") - pd.Timedelta(days=1)].iloc[-22:]
        assert held[month].tolist() == pytest.approx([0.0001 / known.var()] * len(held[month]))


def test_the_stock_bond_case_holds_the_series_that_did_better_over_ten_months():
    data = market_for("cases/toy_stock_bond", effect="trend")
    held = run_market_case("cases/toy_stock_bond", data).held
    stocks, bonds = data.series("mkt").to_numpy(), data.series("bond").to_numpy()
    assert held["mkt"].tolist() == [float(stocks[t - 10 : t].sum() > bonds[t - 10 : t].sum()) for t in range(10, len(stocks))]
    assert (held["mkt"] + held["bond"] == 1).all()


def test_the_benchmark_is_the_unscaled_factor_or_the_fixed_mix():
    data = market_for("cases/toy_scaled_factor")
    periods = run_market_case("cases/toy_scaled_factor", data).periods
    np.testing.assert_allclose(periods["benchmark"], data.series("fac")[periods.index])
    data = market_for("cases/toy_stock_bond")
    periods = run_market_case("cases/toy_stock_bond", data).periods
    mix = 0.6 * data.series("mkt") + 0.4 * data.series("bond")
    np.testing.assert_allclose(periods["benchmark"], mix[periods.index])


@pytest.mark.parametrize(
    "body", ["return data.series('mkt')", "return pd.DataFrame({'mkt': data.series('mkt')})"]
)
def test_several_traded_series_need_one_column_each(tmp_path, body):
    source = f"import pandas as pd\n\n\ndef compute_weights(data):\n    {body}\n"
    case = write_case(source, "cases/toy_stock_bond", tmp_path)
    with pytest.raises(ValueError, match="one column per traded series"):
        run_market_case(case, market_for("cases/toy_stock_bond"))
