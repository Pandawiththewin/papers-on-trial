"""The coder's tests for asness2012: made-up series only, one or more per rule of spec.yaml."""

import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pot.market.data import MarketData
from pot.market.runner import load_weights_function, run_market_case
from pot.market.spec import load_market_spec

CASE = Path(__file__).parent


def data_of(mkt, bond, first="1930-01-31", **others) -> MarketData:
    months = pd.date_range(first, periods=len(mkt), freq="ME")
    table = {"mkt": mkt, "bond": bond, **others}
    return MarketData(pd.DataFrame(table, index=months, dtype=float), "monthly")


def weights(data) -> pd.DataFrame:
    return load_weights_function(CASE)(data)


def swings(size: float, months: int) -> list[float]:
    """+size, -size, and so on: any 36 of them have average 0 and standard deviation size * root(36/35)."""
    return [size if t % 2 == 0 else -size for t in range(months)]


def test_R1_one_weight_for_stocks_and_one_for_bonds():
    assert list(weights(data_of(swings(0.02, 40), swings(0.01, 40))).columns) == ["mkt", "bond"]


def test_R2_months_before_1929_are_used():
    # 36 returns from January 1926 end in December 1928, so the first weights are dated January 1929 (row 36).
    held = weights(data_of(swings(0.02, 40), swings(0.01, 40), first="1926-01-31"))
    assert f"{held.dropna().index[0]:%Y-%m}" == "1929-01"


def test_R3_the_series_are_used_as_they_are_and_rf_is_not_read():
    mkt, bond = swings(0.02, 40), swings(0.01, 40)
    with_bills = weights(data_of(mkt, bond, rf=swings(0.5, 40)))
    pd.testing.assert_frame_equal(with_bills, weights(data_of(mkt, bond)))


def test_R4_R5_the_window_is_the_36_months_before_t_and_leaves_out_month_t():
    # Row 36 holds a wild stock return. Its own weights must not see it; those of row 37 must.
    mkt, bond = swings(0.02, 40), swings(0.01, 40)
    mkt[36] = 0.5
    held = weights(data_of(mkt, bond))
    assert held["mkt"].iloc[36] == pytest.approx(1 / 3)
    # Rows 1 to 36: 17 returns of +2%, 18 of -2% and one of 50%.
    window = [-0.02] * 18 + [0.02] * 17 + [0.5]
    stocks, bonds = 1 / np.std(window, ddof=1), 1 / (0.01 * math.sqrt(36 / 35))
    assert held["mkt"].iloc[37] == pytest.approx(stocks / (stocks + bonds))


def test_R5_fewer_than_36_returns_give_no_portfolio():
    held = weights(data_of(swings(0.02, 40), swings(0.01, 40)))
    assert held.iloc[:36].isna().all().all()
    assert held.iloc[36:].notna().all().all()


@pytest.mark.parametrize("name", ["mkt", "bond"])
def test_R5_a_missing_return_empties_both_weights_while_in_the_window(name):
    series = {"mkt": swings(0.02, 80), "bond": swings(0.01, 80)}
    series[name][40] = math.nan
    held = weights(data_of(series["mkt"], series["bond"]))
    assert held.iloc[41:77].isna().all().all()  # rows 41 to 76 have row 40 among their 36 months
    assert held.iloc[36:41].notna().all().all() and held.iloc[77:].notna().all().all()


def test_R5_a_volatility_of_zero_gives_no_weight():
    # No rule covers it: one over zero is not a weight, so the month stays empty.
    held = weights(data_of(swings(0.02, 40), [0.0] * 40))
    assert held.iloc[36:].isna().all().all()


def test_R5_36_equal_returns_after_varied_ones_give_no_portfolio():
    # Stocks vary in rows 0 to 39 and then return 1% in every month. Rows 76 to 79 have only such months among
    # their 36, so both weights are empty there. Row 75 still sees row 39, so it has a portfolio. With these seeded
    # varied returns the rolling deviation of rows 76 to 79 comes out a hair above zero, not zero.
    mkt = [*np.random.default_rng(33).normal(0.0, 0.05, 40), *[0.01] * 40]
    held = weights(data_of(mkt, swings(0.01, 80)))
    assert held.iloc[76:].isna().all().all()
    assert held.iloc[36:76].notna().all().all()


def test_R6_R7_one_over_the_volatility_scaled_to_add_up_to_one():
    # Volatilities 4 to 1, so raw weights 1 to 4: 1/5 in stocks and 4/5 in bonds.
    held = weights(data_of(swings(0.04, 40), swings(0.01, 40))).iloc[36:]
    assert held["mkt"].tolist() == pytest.approx([0.2] * 4)
    assert held["bond"].tolist() == pytest.approx([0.8] * 4)


def test_R8_the_weights_are_formed_anew_every_month_and_no_cost_is_taken_off():
    rng_mkt = [0.01 * ((7 * t) % 11 - 5) for t in range(48)]
    data = data_of(rng_mkt, swings(0.01, 48))
    run = run_market_case(CASE, data)
    held = weights(data)
    assert held["mkt"].iloc[36:].nunique() > 1
    earned = (held.shift(1) * pd.DataFrame({"mkt": data.series("mkt"), "bond": data.series("bond")})).iloc[37:].sum(axis=1)
    np.testing.assert_allclose(run.periods["strategy"], earned, rtol=0, atol=1e-12)


def test_R9_R10_the_benchmark_is_60_40_and_alpha_is_judged():
    spec = load_market_spec(CASE / "spec.yaml")
    assert dict(spec.benchmark) == {"mkt": 0.6, "bond": 0.4} and spec.judged == "alpha"
    data = data_of([0.01 * ((7 * t) % 11 - 5) for t in range(60)], swings(0.01, 60))
    run = run_market_case(CASE, data)
    mix = 0.6 * data.series("mkt") + 0.4 * data.series("bond")
    np.testing.assert_allclose(run.periods["benchmark"], mix.iloc[37:], rtol=0, atol=1e-12)
    # All months are inside 1929 to 2009: alpha is the intercept of the strategy on the mix.
    slope, intercept = np.polyfit(run.periods["benchmark"], run.periods["strategy"], 1)
    assert run.beta == pytest.approx(slope) and run.periods["judged"].mean() == pytest.approx(intercept)
