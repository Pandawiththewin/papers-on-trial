import numpy as np
import pandas as pd
import pytest

from pot.market import api
from pot.market.data import MarketData, cut_after

# Friday 1 January is closed, and most of January is left out to keep the table short.
DAYS = pd.to_datetime(
    ["1998-12-28", "1998-12-29", "1998-12-30", "1998-12-31", "1999-01-04", "1999-01-05", "1999-01-06", "1999-01-29"]
)
NAN = np.nan


def market(events=None):
    return MarketData(pd.DataFrame({"mkt": np.arange(8.0)}, index=DAYS), "daily", events)


def meetings(*rows):
    dates, known = zip(*rows)
    return {"fomc": pd.DataFrame({"date": pd.to_datetime(list(dates)), "known_from": pd.to_datetime(list(known))})}


@pytest.mark.parametrize(
    "helper, today, tomorrow",
    [
        (api.trading_day_of_month, [1, 2, 3, 4, 1, 2, 3, 4], [2, 3, 4, 1, 2, 3, 4, NAN]),
        (api.trading_day_from_month_end, [4, 3, 2, 1, 4, 3, 2, 1], [3, 2, 1, 4, 3, 2, 1, NAN]),
        (api.day_of_week, [0, 1, 2, 3, 0, 1, 2, 4], [1, 2, 3, 0, 1, 2, 4, NAN]),
        (api.month_of_year, [12, 12, 12, 12, 1, 1, 1, 1], [12, 12, 12, 1, 1, 1, 1, NAN]),
    ],
)
def test_calendar_helpers(helper, today, tomorrow):
    np.testing.assert_array_equal(helper(market()), today)
    np.testing.assert_array_equal(helper(market(), ahead=1), tomorrow)
    assert helper(market()).index.equals(DAYS)


@pytest.mark.parametrize("helper", [api.trading_day_of_month, api.day_of_week])
def test_calendar_helpers_do_not_look_at_values(helper):
    assert helper(cut_after(market(), DAYS[2])).equals(helper(market()))


def test_looking_back_with_ahead_is_refused():
    with pytest.raises(ValueError, match="ahead"):
        api.month_of_year(market(), ahead=-1)


def test_distance_to_events_in_trading_days():
    data = market(meetings(("1998-12-30", "1998-01-01"), ("1999-01-06", "1998-01-01")))
    np.testing.assert_array_equal(api.days_to_event(data, "fomc"), [2, 1, 0, 3, 2, 1, 0, NAN])
    np.testing.assert_array_equal(api.days_since_event(data, "fomc"), [NAN, NAN, 0, 1, 2, 3, 0, 1])
    np.testing.assert_array_equal(api.days_to_event(data, "fomc", ahead=1), [1, 0, 3, 2, 1, 0, NAN, NAN])
    np.testing.assert_array_equal(api.days_since_event(data, "fomc", ahead=1), [NAN, 0, 1, 2, 3, 0, 1, NAN])


def test_an_event_on_a_closed_day_counts_on_the_next_trading_day():
    data = market(meetings(("1999-01-01", "1998-01-01")))
    np.testing.assert_array_equal(api.days_to_event(data, "fomc"), [4, 3, 2, 1, 0, NAN, NAN, NAN])


def test_an_event_does_not_exist_before_it_is_announced():
    data = market(meetings(("1999-01-05", "1998-12-31")))
    np.testing.assert_array_equal(api.days_to_event(data, "fomc"), [NAN, NAN, NAN, 2, 1, 0, NAN, NAN])
    surprise = market(meetings(("1999-01-05", "1999-01-05")))
    np.testing.assert_array_equal(api.days_since_event(surprise, "fomc", ahead=1), [NAN] * 5 + [1, 2, NAN])


def test_events_outside_the_calendar_are_ignored():
    data = market(meetings(("1998-12-01", "1998-01-01"), ("1999-03-01", "1998-01-01")))
    assert api.days_to_event(data, "fomc").isna().all()
    assert api.days_since_event(data, "fomc").isna().all()


def test_month_end_values_are_held_until_the_next_month_end():
    held = api.hold_from_month_end(market(), market().series("mkt"))
    np.testing.assert_array_equal(held, [NAN, NAN, NAN, 3, 3, 3, 3, 7])
