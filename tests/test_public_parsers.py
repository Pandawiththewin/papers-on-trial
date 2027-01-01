import re
from datetime import date

import numpy as np
import pandas as pd
import pytest

import public_files as made
from pot.public import events, french, goyal
from pot.public.layout import LayoutError


def one(data):
    return {"file": data}


def day(text):
    return pd.Timestamp(text)


def small(text, **settings):
    return one(made.zipped(f__csv=text))


FACTORS = """Made up by hand.

,Mkt-RF,SMB,HML,RF
192607,    2.96,   -2.56,   -2.43,    0.22
192608,  -99.99,   -1.17,    3.82,    0.25

 Annual Factors: January-December
,Mkt-RF,SMB,HML,RF
1927,   29.47,   -2.04,   -4.54,    3.12

Copyright
"""


def test_monthly_factors_are_decimals_dated_at_the_month_end():
    table = french.factors("monthly")(small(FACTORS))["factors"].table
    assert list(table.index) == [day("1926-07-31"), day("1926-08-31")]
    assert table.loc["1926-07-31"].to_dict() == pytest.approx({"Mkt-RF": 0.0296, "SMB": -0.0256, "HML": -0.0243, "RF": 0.0022})
    assert np.isnan(table.loc["1926-08-31", "Mkt-RF"])


def test_daily_dates_are_year_month_day():
    table = french.factors("daily")(small(",Mkt-RF,RF\n19260708,1.0,0.1\n19260709,2.0,0.1\n"))["factors"].table
    assert list(table.index) == [day("1926-07-08"), day("1926-07-09")]


@pytest.mark.parametrize(
    "text, words",
    [
        (FACTORS.replace("192608", "192606"), "rise"),
        (FACTORS.replace("192608", "192613"), "year, month, day"),
        (FACTORS.replace("RF\n1926", "TB\n1926"), "no column RF"),
        (FACTORS.replace("-1.17,", ""), "more or fewer"),
        (FACTORS.replace("-1.17", "abc"), "not a number"),
        (FACTORS.replace(",Mkt-RF,SMB,HML,RF\n1926", "\n1926"), "names the columns"),
        (FACTORS.replace("SMB,HML,RF\n1926", "RF,HML,RF\n1926"), "two have the same"),
        ("nothing here", "no table"),
        (FACTORS + "\n" + FACTORS, "2 such tables"),
    ],
)
def test_a_strange_factor_file_is_refused(text, words):
    with pytest.raises(LayoutError, match=words):
        french.factors("monthly")(small(text))


def test_returns_that_are_not_percent_are_refused():
    dates = made.months(1980, 2020)
    text = made.csv_table("", ["Mkt-RF", "RF"], dates.strftime("%Y%m"), made.draws(1, len(dates), 2, 0.05))
    with pytest.raises(LayoutError, match="percent"):
        french.factors("monthly")(small(text))


def test_what_is_not_a_zip_archive_is_refused():
    with pytest.raises(LayoutError, match="zip"):
        french.factors("monthly")(one(b"<html>"))


@pytest.mark.parametrize("frequency", ["daily", "monthly"])
def test_portfolios_give_the_value_weighted_table(frequency):
    section = french.portfolios(frequency, 10)(one(made.portfolio_file(frequency, made.DECILES, 20)))["value weighted"]
    dates = made.days() if frequency == "daily" else made.months()
    expected = made.draws(20, len(dates), 10, 1.2 if frequency == "daily" else 5.0, 0.05 if frequency == "daily" else 0.9) / 100
    assert section.table.index.equals(pd.DatetimeIndex(dates, freq=None))
    assert list(section.table.columns) == made.DECILES
    np.testing.assert_allclose(section.table.to_numpy(), expected)


def test_portfolios_need_the_right_number_of_columns():
    with pytest.raises(LayoutError, match="10 portfolios, not 30"):
        french.portfolios("monthly", 30)(one(made.portfolio_file("monthly", made.DECILES, 20)))


def test_the_ratios_of_book_to_market_are_not_percent():
    text = "  Value Weighted Average of BE/ME\n  Calculated for June of t to June of t+1\n,LoBM,HiBM\n199001,0.5,1.5\n199002,-99.99,1.6\n"
    table = french.book_to_market(small(text))["ratio 1"].table
    assert table.loc["1990-01-31", "HiBM"] == 1.5 and np.isnan(table.loc["1990-02-28", "LoBM"])
    with pytest.raises(LayoutError, match="ratios"):
        french.book_to_market(small(FACTORS))


def test_countries_give_the_dollar_return_of_the_wider_market():
    table = french.countries(one(made.country_file()))["dollar market returns"].table
    assert sorted(table.columns) == sorted(made.COUNTRIES)
    expected = made.draws(11, len(made.months(1975)), 3, 5.0, 0.8)[:, 0] / 100  # first country, second table, first column
    np.testing.assert_allclose(table["Sweden"].to_numpy(), expected)
    assert table["Ireland"].first_valid_index() == day("1991-01-31")


def test_a_country_without_a_dollar_table_is_refused():
    with pytest.raises(LayoutError, match="Sweden: 0 monthly tables"):
        french.countries(one(made.zipped(Sweden__Dat=made.country_text(1, 1975).replace("Dollar", "Money"))))
    with pytest.raises(LayoutError, match="not the market"):
        french.countries(one(made.zipped(Sweden__Dat=made.country_text(1, 1975).replace("Mkt     High", "High     Mkt"))))


# ---- Goyal ----


def test_the_workbook_of_predictors():
    sheets = goyal.predictors(one(made.goyal_file(("wtexas",))))
    monthly, quarterly = sheets["monthly"].table, sheets["quarterly"].table
    expected = made.draws(7, 66 * 12, 17, 2.0, 0.3) / 100
    assert monthly.index[0] == day("1960-01-31") and monthly.index[-1] == day("2025-12-31")
    assert monthly["wtexas"].iloc[5] == pytest.approx(expected[5, 16]) and monthly["ltr"].iloc[0] == pytest.approx(expected[0, 11])
    assert np.isnan(monthly["b/m"].iloc[0]) and not monthly["b/m"].iloc[1:].isna().any()
    assert quarterly.index[2] == day("1960-09-30") and quarterly["ik"].iloc[2] == pytest.approx(0.03002)


def test_an_absent_cell_does_not_move_its_neighbours():
    table = goyal.predictors(one(made.workbook({"x": [["yyyymm", "a", "b"], [200001, None, 2.0], [200002, 1.0, 3.0]]})))["monthly"].table
    assert np.isnan(table["a"].iloc[0]) and list(table["b"]) == [2.0, 3.0]


@pytest.mark.parametrize(
    "rows, words",
    [
        ([["yyyy", "a"], [2000, 1.0]], "yyyymm"),
        ([["yyyymm", "a", "A"], [200001, 1.0, 2.0]], "same name"),
        ([["yyyymm", "a"], [200001, "many"]], "not a number"),
        ([["yyyymm", "a"], [200002, 1.0], [200001, 1.0]], "rise"),
    ],
)
def test_a_strange_workbook_is_refused(rows, words):
    with pytest.raises(LayoutError, match=words):
        goyal.predictors(one(made.workbook({"x": rows})))
    with pytest.raises(LayoutError, match="workbook"):
        goyal.workbook(b"<html>")


# ---- meetings ----

EIGHT = [f"{m} 20-21 Meeting - 2017" for m in ("March", "May", "June", "July", "September", "October", "December")]


def meeting_days(headings, kind="scheduled"):
    return list(events.meetings({"fomchistorical2017.htm": made.old_fed_page(2017, headings)})[kind].table["date"])


@pytest.mark.parametrize(
    "heading, last",
    [
        ("January 29-30 Meeting - 2017", "2017-01-30"),
        ("January 30 Meeting - 2017", "2017-01-30"),
        ("Jan/Feb 31-1 Meeting - 2017", "2017-02-01"),
        ("January/February 31-1 Meeting - 2017", "2017-02-01"),
        ("January 31-February 1 Meeting - 2017", "2017-02-01"),
        ("January 31\u2013February 1 Meeting - 2017", "2017-02-01"),
    ],
)
def test_a_meeting_is_dated_on_its_last_day(heading, last):
    assert meeting_days([heading, *EIGHT])[0] == day(last)


def test_calls_votes_and_cancelled_meetings_are_left_out_and_sudden_ones_kept_apart():
    headings = ["January 9 Conference Call - 2017", "October 20, 21, 22, and 23 Conference Calls - 2017", "March 2 (unscheduled) Meeting - 2017", "March 17-18 (cancelled) Meeting - 2017",
                "March 19 (notation vote) - 2017", "October 16 (unscheduled) - 2017", *EIGHT]  # fmt: skip
    assert len(meeting_days(headings)) == 7
    rows = events.meetings({"fomchistorical2017.htm": made.old_fed_page(2017, headings)})["unscheduled"].table
    assert list(rows["date"]) == [day("2017-03-02"), day("2017-10-16")] == list(rows["known_from"])


def test_meetings_on_neighbouring_days_are_one():
    days = meeting_days(["January 15 Meeting - 2017", "January 16 Meeting - 2017", *EIGHT])
    assert days[0] == day("2017-01-16") and len(days) == 8


def test_a_scheduled_meeting_is_known_from_the_first_day_of_its_year():
    rows = events.meetings({"fomchistorical2017.htm": made.old_fed_page(2017, EIGHT)})["scheduled"].table
    assert set(rows["known_from"]) == {day("2017-01-01")}


@pytest.mark.parametrize(
    "headings, words",
    [
        (["Jnuary 29-30 Meeting - 2017", *EIGHT], "month's name"),
        (["January 29 & 30 Meeting - 2017", *EIGHT], "cannot be read"),
        (["January 30-29 Meeting - 2017", *EIGHT], "before it starts"),
        (["February 29-30 Meeting - 2017", *EIGHT], "does not exist"),
        (["January 29 (by phone) Meeting - 2017", *EIGHT], "remark"),
        (EIGHT[:2], "2 scheduled"),
    ],
)
def test_a_strange_page_of_meetings_is_refused(headings, words):
    with pytest.raises(LayoutError, match=words):
        meeting_days(headings)


def test_the_calendar_page():
    rows = [("January", "31-1"), ("Apr/May", "30-1"), ("June", "17-18*"), ("July", "29-30"), ("August", "22 (notation vote)"),
            ("September", "16-17*"), ("December", "9-10*")]  # fmt: skip
    with pytest.raises(LayoutError, match="before it starts"):
        events.meetings({events.CALENDAR: made.fed_calendar([2025], rows)})
    rows[0] = ("Jan/Feb", "31-1")
    table = events.meetings({events.CALENDAR: made.fed_calendar([2025], rows)})["scheduled"].table
    assert [f"{d:%m-%d}" for d in table["date"]] == ["02-01", "05-01", "06-18", "07-30", "09-17", "12-10"]


def test_all_pages_together_and_a_year_left_out():
    files = made.made_up("fed_meetings")
    table = events.meetings(files)["scheduled"].table
    assert len(table) == 8 * 50 and (table["date"].iloc[0], table["date"].iloc[-1]) == (day("1978-01-21"), day("2027-12-21"))
    del files["fomchistorical1999.htm"]
    with pytest.raises(LayoutError, match="no meetings"):
        events.meetings(files)


# ---- releases ----


def test_release_days_of_the_three_reports():
    found = events.releases({"schedule2012.htm": made.release_page(2012)})
    assert {key: len(section.table) for key, section in found.items()} == {"jobs": 12, "cpi": 12, "ppi": 12}
    assert found["jobs"].table["date"].iloc[0] == day("2012-01-05") and found["ppi"].table["date"].iloc[0] == day("2012-01-10")
    assert set(found["cpi"].table["known_from"]) == {day("2012-01-01")}


def test_before_1961_a_release_was_known_on_its_day_only():
    rows = events.known_list([date(1960, 5, 6), date(1961, 5, 5)], events.PLANNED_FROM)
    assert list(rows["known_from"]) == [day("1960-05-06"), day("1961-01-01")]


def test_a_strange_schedule_is_refused():
    page = made.release_page(2012).decode()
    with pytest.raises(LayoutError, match="weekday"):
        events.releases({"schedule2012.htm": page.replace("Thursday, January 05", "Friday, January 05").encode()})
    with pytest.raises(LayoutError, match="weekday"):
        events.releases({"schedule2013.htm": page.encode()})
    with pytest.raises(LayoutError, match="written weekday"):
        events.releases({"schedule2012.htm": page.replace("Thursday, January 05, 2012", "05/01/2012").encode()})
    with pytest.raises(LayoutError, match="twelve"):
        events.releases({"schedule2012.htm": re.sub("Producer Price Index", "Something", page).encode()})


# ---- moon ----


def test_phases_of_the_moon_fall_on_known_days():
    """Published times, in universal time: new moon 2000-01-06 18:14, full moon 2000-01-21 04:40, and two eclipses."""
    assert abs(events.moon_time(0, events.NEW) - pd.Timestamp("2000-01-06 18:14")) < pd.Timedelta(minutes=10)
    assert abs(events.moon_time(0, events.FULL) - pd.Timestamp("2000-01-21 04:40")) < pd.Timedelta(minutes=10)
    new, full = (set(events.moons(phase)["date"]) for phase in (events.NEW, events.FULL))
    assert {day("1999-08-11"), day("2017-08-21")} <= new and {day("2019-01-21"), day("2018-07-27")} <= full


def test_every_phase_is_known_a_year_ahead_and_none_is_left_out():
    rows = events.moons(events.FULL, 1990, 2010)
    gaps = rows["date"].diff().dt.days.dropna()
    assert gaps.between(29, 31).all() and rows["date"].iloc[0] == day("1990-01-11") and rows["date"].iloc[-1] == day("2010-12-21")
    assert (rows["date"] - rows["known_from"] == pd.Timedelta(days=366)).all()
