"""Tests of the code of lucca2015, on made-up data. Each is named after the rule of spec.yaml that it shows."""

from pathlib import Path

import pandas as pd
import pytest

from pot.market.data import MarketData
from pot.market.runner import load_weights_function, run_market_case
from pot.market.spec import load_market_spec

CASE = Path(__file__).parent

# Two made-up weeks, Monday 7 to Friday 18 June 1999, every weekday open.
TWO_WEEKS = pd.bdate_range("1999-06-07", "1999-06-18", freq="B")
LONG_BEFORE = "1900-01-01"


def data_for(days, *meetings, returns=0.001):
    """A meeting is a statement day, or (statement day, the day on which it became known)."""
    rows = [meeting if isinstance(meeting, tuple) else (meeting, LONG_BEFORE) for meeting in meetings]
    events = pd.DataFrame(
        {"date": pd.to_datetime([day for day, _ in rows]), "known_from": pd.to_datetime([known for _, known in rows])}
    )
    return MarketData(pd.DataFrame({"mkt": returns}, index=days), "daily", {"fomc": events})


def weights_of(data):
    return load_weights_function(CASE)(data)


def held(days, *meetings):
    """The dates with a weight of 1. Every other weight must be 0."""
    weights = weights_of(data_for(days, *meetings))
    assert weights.index.equals(days)
    assert weights.isin([0.0, 1.0]).all()
    return [str(day.date()) for day in weights.index[weights == 1.0]]


def test_R1_the_weight_is_dated_on_the_trading_day_before_the_day_whose_return_it_earns():
    # Statement on Monday the 14th. The trading day before is Friday the 11th, three calendar days earlier.
    assert held(TWO_WEEKS, "1999-06-14") == ["1999-06-11"]


def test_R2_R3_the_weights_are_one_series_for_mkt_and_do_not_depend_on_its_values():
    spec = load_market_spec(CASE / "spec.yaml")
    assert spec.traded == ("mkt",)
    calm = weights_of(data_for(TWO_WEEKS, "1999-06-16", returns=0.001))
    # Other values, and none at all: the same weights.
    wild = weights_of(data_for(TWO_WEEKS, "1999-06-16", returns=-0.2))
    empty = weights_of(data_for(TWO_WEEKS, "1999-06-16", returns=float("nan")))
    assert isinstance(calm, pd.Series)
    assert calm.equals(wild) and calm.equals(empty)


def test_R4_a_meeting_counts_only_if_known_at_the_close_of_day_t():
    # Statement Wednesday the 9th, made known on Tuesday the 8th: known at that close, so the 8th is held.
    # Statement Wednesday the 16th, made known on the 16th itself: at the close of the 15th it was not known.
    # Statement Monday the 14th, made known on Saturday the 12th: not known at the close of Friday the 11th.
    meetings = [("1999-06-09", "1999-06-08"), ("1999-06-16", "1999-06-16"), ("1999-06-14", "1999-06-12")]
    assert held(TWO_WEEKS, *meetings) == ["1999-06-08"]


def test_R5_only_26_march_1996_is_dropped():
    # Monday 25 to Friday 29 March 1996. The statement of Tuesday the 26th gives nothing on Monday the 25th.
    # The statement of Thursday the 28th (made up) puts a 1 on Wednesday the 27th.
    days = pd.bdate_range("1996-03-25", "1996-03-29")
    assert held(days, "1996-03-26", "1996-03-28") == ["1996-03-27"]


def test_R6_R7_the_window_is_one_day_from_close_to_close():
    # Statement Wednesday the 16th. Only Tuesday the 15th is held: not also the 14th, not the 16th.
    assert held(TWO_WEEKS, "1999-06-16") == ["1999-06-15"]


def test_R8_a_closed_statement_day_gives_no_position_and_is_not_moved():
    # Wednesday the 16th is closed. Neither Tuesday the 15th (before the closed day) nor, for a meeting moved to
    # Thursday the 17th, that same Tuesday is held. A Saturday meeting gives nothing on Friday the 11th.
    days = TWO_WEEKS.drop(pd.Timestamp("1999-06-16"))
    assert held(days, "1999-06-16", "1999-06-12") == []


def test_R8_no_meeting_the_first_date_and_the_last_date_give_zero_not_empty():
    assert held(TWO_WEEKS) == []
    # A statement on the first date has no day before it. One after the data leaves the last date at 0.
    assert held(TWO_WEEKS, "1999-06-07", "1999-06-21") == []


def test_R8_a_day_listed_twice_gives_a_weight_of_one():
    assert held(TWO_WEEKS, "1999-06-16", "1999-06-16") == ["1999-06-15"]


@pytest.mark.parametrize("year", [1970, 2025])
def test_R9_the_same_rule_holds_outside_the_papers_years(year):
    days = pd.bdate_range(f"{year}-06-02", f"{year}-06-13")
    assert held(days, str(days[5].date())) == [str(days[4].date())]


def test_R10_the_run_earns_the_plain_excess_return_of_the_statement_day_and_zero_on_other_days():
    # June 1999, 22 weekdays. Every day returns 0.001, the statement day, Wednesday the 16th, returns 0.02.
    days = pd.bdate_range("1999-06-01", "1999-06-30")
    returns = pd.Series(0.001, index=days)
    returns["1999-06-16"] = 0.02
    run = run_market_case(CASE, data_for(days, "1999-06-16", returns=returns))
    strategy = run.periods["strategy"]
    assert strategy["1999-06-16"] == pytest.approx(0.02)
    assert strategy.sum() == pytest.approx(0.02)
