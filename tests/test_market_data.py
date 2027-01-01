import numpy as np
import pandas as pd
import pytest

from pot.market.data import MarketData, case_view, check_whole_months, cut_after, poison_after
from pot.market.spec import MarketSpec, SeriesNeed

DAYS = pd.to_datetime(["1999-12-28", "1999-12-29", "1999-12-30", "1999-12-31", "2000-01-03"])
EVENTS = pd.DataFrame(
    {
        "date": pd.to_datetime(["1999-12-29", "2000-01-03"]),
        "known_from": pd.to_datetime(["1999-12-28", "1999-12-30"]),
    }
)
CUT = pd.Timestamp("1999-12-29")


def table(**columns):
    return pd.DataFrame(columns or {"mkt": [0.01, 0.02, 0.03, 0.04, 0.05], "dy": [1.0, np.nan, 3.0, 4.0, 5.0]}, index=DAYS)


def spec_for(series, events=()):
    return MarketSpec("demo", "Demo", "daily", series, events, "excess", 1999, 1999, 1999, 1, (), ())


def test_series_cover_the_whole_calendar_and_are_copies():
    data = MarketData(table(), "daily", {"fomc": EVENTS})
    mine, meetings = data.series("mkt"), data.events("fomc")
    mine.iloc[0] = 9.0
    meetings.iloc[0, 0] = pd.Timestamp("1990-01-01")
    assert data.series("mkt").tolist() == [0.01, 0.02, 0.03, 0.04, 0.05]
    assert data.events("fomc")["date"].tolist() == EVENTS["date"].tolist()
    assert data.calendar.equals(DAYS)


def test_unknown_names_are_refused():
    data = MarketData(table(), "daily")
    with pytest.raises(KeyError, match="vix"):
        data.series("vix")
    with pytest.raises(KeyError, match="fomc"):
        data.events("fomc")


@pytest.mark.parametrize(
    "bad, frequency, message",
    [
        (table().iloc[::-1], "daily", "increasing"),
        (table().iloc[[0, 0, 1]], "daily", "increasing"),
        (table().reset_index(drop=True), "daily", "dates"),
        (table().set_index(DAYS + pd.Timedelta(hours=1)), "daily", "time of day"),
        (table(mkt=[0.0, np.inf, 0.0, 0.0, 0.0]), "daily", "mkt has 1 infinite"),
        (table(mkt=list("abcde")), "daily", "mkt is not numeric"),
        (table(), "weekly", "frequency"),
        (table(), "monthly", "one date"),
        (table().iloc[[0]].set_index(DAYS[[0]]).reindex(pd.to_datetime(["1999-01-29", "1999-03-31"])), "monthly", "one date"),
    ],
)
def test_a_malformed_table_is_refused(bad, frequency, message):
    with pytest.raises(ValueError, match=message):
        MarketData(bad, frequency)


def test_a_malformed_event_list_is_refused():
    with pytest.raises(ValueError, match="known_from"):
        MarketData(table(), "daily", {"fomc": EVENTS[["date"]]})
    with pytest.raises(ValueError, match="1 missing"):
        MarketData(table(), "daily", {"fomc": EVENTS.assign(known_from=[pd.NaT, DAYS[0]])})


def test_a_case_sees_only_what_it_declared_with_the_lag_applied():
    data = MarketData(table(), "daily", {"fomc": EVENTS, "cpi": EVENTS})
    view = case_view(spec_for((SeriesNeed("mkt", 0), SeriesNeed("dy", 2)), ("fomc",)), data)
    np.testing.assert_array_equal(view.series("dy"), [np.nan, np.nan, 1.0, np.nan, 3.0])
    assert view.series("mkt").tolist() == [0.01, 0.02, 0.03, 0.04, 0.05]
    with pytest.raises(KeyError):
        view.events("cpi")
    with pytest.raises(KeyError):
        case_view(spec_for((SeriesNeed("mkt", 0),)), data).series("dy")


def test_a_case_and_its_data_must_use_the_same_calendar():
    monthly = MarketData(table().iloc[[3, 4]], "monthly")
    with pytest.raises(ValueError, match="daily"):
        case_view(spec_for((SeriesNeed("mkt", 0),)), monthly)


def test_cutting_empties_later_values_and_keeps_the_calendar():
    cut = cut_after(MarketData(table(), "daily", {"fomc": EVENTS}), CUT)
    assert cut.calendar.equals(DAYS)
    np.testing.assert_array_equal(cut.series("mkt"), [0.01, 0.02, np.nan, np.nan, np.nan])
    # The second meeting was announced on 30 December, so on the 29th nobody knew of it.
    assert cut.events("fomc")["date"].tolist() == [pd.Timestamp("1999-12-29")]


def test_an_event_already_announced_survives_the_cut():
    cut = cut_after(MarketData(table(), "daily", {"fomc": EVENTS}), pd.Timestamp("1999-12-30"))
    assert len(cut.events("fomc")) == 2


def test_poison_changes_one_later_input_and_nothing_else():
    data = MarketData(table(), "daily", {"fomc": EVENTS})
    bad = poison_after(data, CUT, "dy")
    np.testing.assert_allclose(bad.series("dy"), [1.0, np.nan, -30.5, -40.5, -50.5])
    assert bad.series("mkt").equals(data.series("mkt"))
    assert bad.events("fomc").equals(data.events("fomc"))
    moved = poison_after(data, CUT, "fomc").events("fomc")["date"]
    assert moved.iloc[0] == EVENTS["date"].iloc[0]
    assert moved.iloc[1] != EVENTS["date"].iloc[1]


def test_part_months_at_either_end_are_refused():
    days = pd.bdate_range("1999-11-01", "1999-12-31")
    check_whole_months(days, 2)
    check_whole_months(days[2:-2], 2)  # two weekdays short at each end could be holidays
    with pytest.raises(ValueError, match="first month"):
        check_whole_months(days[3:], 2)
    with pytest.raises(ValueError, match="last month"):
        check_whole_months(days[:-3], 2)
