"""The coder's tests, on made-up data: one or more for each rule of spec.yaml."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pot.market.data import MarketData
from pot.market.runner import load_weights_function, run_market_case

CASE = Path(__file__).parent
NORTH = "country_Sweden"
SOUTH = "country_Austrlia"


def make_data(start="1990-01", periods=24, north=0.01, south=0.02):
    calendar = pd.date_range(start, periods=periods, freq="ME")
    table = pd.DataFrame({NORTH: north, SOUTH: south, "rf": 0.0}, index=calendar)
    return MarketData(table, "monthly")


def varying(periods):
    # The same wiggle in both markets: the engine refuses a benchmark that never moves.
    wiggle = np.arange(periods) % 5 / 1000
    return make_data("1990-01", periods, north=0.01 + wiggle, south=0.02 + wiggle), wiggle


def weights_of(data):
    return load_weights_function(CASE)(data)


def test_R1_two_markets_are_held_and_never_both():
    weights = weights_of(make_data())
    assert sorted(weights.columns) == sorted([NORTH, SOUTH])
    assert (weights[NORTH] * weights[SOUTH] == 0).all()


def test_R2_R4_the_row_of_each_month_sets_the_next_months_market():
    # Rows September to February hold Sweden, rows March to August hold Australia.
    weights = weights_of(make_data("1990-01", 12))
    #        Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec
    north = [1, 1, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1]
    assert weights[NORTH].tolist() == north
    assert weights[SOUTH].tolist() == [1 - w for w in north]


def test_R3_all_of_the_money_is_in_one_market_without_cash_or_shorts():
    weights = weights_of(make_data(periods=36))
    assert set(weights.to_numpy().ravel()) == {0.0, 1.0}
    assert (weights.sum(axis=1) == 1.0).all()


def test_R4_sweden_earns_october_to_march():
    # Sweden earns 1 percent and Australia 2 percent a month. The row of month t earns month t+1.
    data, wiggle = varying(24)
    run = run_market_case(CASE, data)
    gross = dict(zip(run.monthly["yyyymm"], run.monthly["strategy"]))
    extra = dict(zip((data.calendar.year * 100 + data.calendar.month).tolist(), wiggle))
    for month in (199010, 199011, 199012, 199101, 199102, 199103):
        assert gross[month] == pytest.approx(0.01 + extra[month])
    for month in (199104, 199105, 199106, 199107, 199108, 199109):
        assert gross[month] == pytest.approx(0.02 + extra[month])


def test_R5_returns_do_not_change_the_weights():
    rng = np.random.default_rng(0)
    calm = weights_of(make_data(periods=30))
    wild = make_data(periods=30, north=rng.normal(0, 0.2, 30), south=np.nan)
    pd.testing.assert_frame_equal(weights_of(wild), calm)


def test_R5_there_is_no_start_up_window():
    # One row alone, and a calendar that starts in the middle of a season.
    assert weights_of(make_data("1990-07", 1))[SOUTH].tolist() == [1.0]
    assert weights_of(make_data("1990-11", 5)).notna().all().all()


def test_R6_timing_takes_off_half_of_each_market():
    # In a month held in Australia: 2 percent less half of 1 and half of 2 percent, which is 0.5 percent.
    # 25 rows earn 24 months, two whole years, so each market is held exactly half of the time.
    run = run_market_case(CASE, varying(25)[0])
    judged = dict(zip(run.monthly["yyyymm"], run.monthly["ret_ls"]))
    assert judged[199104] == pytest.approx(0.005)
    assert judged[199010] == pytest.approx(-0.005)
