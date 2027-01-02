"""The coder's tests of mcconnell2008, one or more per rule, on made-up data."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pot.market.data import MarketData
from pot.market.runner import load_weights_function, run_market_case

CASE = Path(__file__).parent

# Weekdays of January to March 2001, whole months as the engine requires.
DAYS = pd.bdate_range("2001-01-01", "2001-03-30")
# A return of its own on every day: the engine refuses a market that never moves.
RAMP = np.arange(1, len(DAYS) + 1) / 10_000


def data_for(days, returns=None):
    values = np.full(len(days), 0.001) if returns is None else returns
    return MarketData(pd.DataFrame({"mkt": values}, index=pd.DatetimeIndex(days)), "daily")


def weights(days, returns=None):
    return load_weights_function(CASE)(data_for(days, returns))


def held_days(days, first="1900-01-01", last="2100-01-01"):
    """The dates from first to last whose return is earned: a weight on a row is held on the next row."""
    w = weights(days).to_numpy()
    earned = [day for day, before in zip(days[1:], w[:-1]) if before == 1.0]
    return [str(day.date()) for day in earned if pd.Timestamp(first) <= day <= pd.Timestamp(last)]


# January: Day -1 is 31 January. February: Days +1 to +3 are 1, 2, 5; Day -1 is 28 February.
# March: Days +1 to +3 are 1, 2, 5.
FOUR_DAYS = [
    "2001-01-31", "2001-02-01", "2001-02-02", "2001-02-05",
    "2001-02-28", "2001-03-01", "2001-03-02", "2001-03-05",
]  # fmt: skip


def test_R1_one_series_of_weights_for_the_market():
    result = weights(DAYS)
    assert isinstance(result, pd.Series)
    assert result.index.equals(DAYS)


def test_R2_R3_the_days_held_are_day_minus_1_to_day_plus_3():
    assert held_days(DAYS, "2001-01-15", "2001-03-15") == FOUR_DAYS


def test_R3_the_turn_of_a_year_is_like_any_other():
    days = pd.bdate_range("2001-12-03", "2002-01-31")
    assert held_days(days, "2001-12-15", "2002-01-15") == ["2001-12-31", "2002-01-01", "2002-01-02", "2002-01-03"]


def test_R4_the_weight_stands_on_the_row_before_the_day_it_earns():
    # Rows of Day -2, -1, +1, +2 around January to February: 30, 31 January, 1 and 2 February.
    result = weights(DAYS)
    assert result[["2001-01-30", "2001-01-31", "2001-02-01", "2001-02-02"]].tolist() == [1.0] * 4


def test_R5_every_other_row_holds_bills():
    result = weights(DAYS)
    # Day -3 (29 January), Day +3 (5 February), mid-month, and Day -3 of February (26 February).
    assert result[["2001-01-29", "2001-02-05", "2001-02-14", "2001-02-26"]].tolist() == [0.0] * 4
    assert set(result) == {0.0, 1.0}


def test_R6_the_dates_of_the_data_are_the_trading_days():
    # Saturday 31 March 2001 as a session: it is then the last of March, and Friday 30 is not.
    days = pd.DatetimeIndex(sorted([*pd.bdate_range("2001-03-01", "2001-04-30"), pd.Timestamp("2001-03-31")]))
    assert held_days(days, "2001-03-15", "2001-04-15") == ["2001-03-31", "2001-04-02", "2001-04-03", "2001-04-04"]


def test_R6_no_return_enters_and_there_is_no_start_up_window():
    noisy = np.random.default_rng(3).normal(0.0, 0.05, len(DAYS))
    result = weights(DAYS)
    assert result.notna().all()
    assert weights(DAYS, noisy).equals(result)


def test_R6_the_first_return_that_can_be_earned_is_the_second_date():
    run = run_market_case(CASE, data_for(DAYS, RAMP))
    assert run.held.index[0] == DAYS[1]


def test_R7_no_date_is_cut_off_by_the_code():
    # Years outside 1926-2005 get weights too; the period is the engine's business.
    days = pd.bdate_range("2011-01-03", "2011-03-31")
    assert weights(days).notna().all()
    assert "2011-02-01" in held_days(days)


def test_R8_the_engine_judges_the_position_less_its_average():
    # The measurement needs nothing from the code: judged = (held - average held) * return.
    run = run_market_case(CASE, data_for(DAYS, RAMP))
    held = run.held["mkt"]
    assert run.periods["judged"].tolist() == pytest.approx(((held - held.mean()) * RAMP[1:]).tolist())
