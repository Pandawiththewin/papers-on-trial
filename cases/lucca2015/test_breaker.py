"""The breaker's tests for lucca2015, written before any code of the case existed.

What the rules ask for, in one sentence: the weight of a trading day is 1 when the next trading day is the
statement day of a listed meeting that was known at that day's close and is not 26 March 1996, and it is 0 on
every other day (R1, R4, R5, R7, R8). The weight is dated on the day of the decision. The engine moves it to the
day on which the return is earned, so the code must not.

`my_weights` is my own computation of that, written from the rules without the engine's helpers. Every small
table is worked out by hand in its comments and checked twice: against my computation, which needs no code of
the case, and against the case's code. The larger made-up markets are compared with my computation date by date.

All data are made up. The one list that comes from the paper is its table of meeting days (p. 56), and it is used
with made-up returns on a made-up calendar.

While the case has no signal.py, every test that needs the code is skipped, and the others still check my
computation and my hand-worked numbers against the tables and against the engine. Once the code is there,
nothing is skipped.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pot.market.data import MarketData, case_view, cut_after
from pot.market.engine import run_weights
from pot.market.runner import case_weights, load_weights_function, run_market_case
from pot.market.spec import load_market_spec
from pot.synth.market import make_market, trading_calendar

CASE = Path(__file__).parent
SPEC = load_market_spec(CASE / "spec.yaml")
DROPPED = pd.Timestamp("1996-03-26")  # R5
LONG_BEFORE = pd.Timestamp("1900-01-01")
MINE, CODE = "by my own computation", "by the code of the case"


# ---------------------------------------------------------------------------------------------------------------
# Made-up data
# ---------------------------------------------------------------------------------------------------------------


def weekdays(first, last, closed=()):
    """A made-up trading calendar: every weekday from first to last, except the days named as closed."""
    days = pd.bdate_range(first, last)
    return pd.DatetimeIndex(days[~days.isin(pd.to_datetime(list(closed)))], freq=None)


def meetings(*rows):
    """An event list. A row is a statement day, or (statement day, the day on which it became known)."""
    rows = [row if isinstance(row, tuple) else (row, LONG_BEFORE) for row in rows]
    return pd.DataFrame(
        {"date": pd.to_datetime([day for day, _ in rows]), "known_from": pd.to_datetime([known for _, known in rows])}
    )


def market(days, fomc, returns=None, **other_lists):
    """Made-up excess returns on these trading days, with this list of meetings. The returns mean nothing."""
    if returns is None:
        returns = np.random.default_rng(len(days)).normal(0.0, 0.01, len(days))
    table = pd.DataFrame({"mkt": np.asarray(returns, dtype=float), "rf": 0.0001}, index=days)
    return MarketData(table, "daily", {"fomc": fomc, **other_lists})


def table_of(data):
    return pd.DataFrame({name: data.series(name) for name in data.series_names}, index=data.calendar)


def with_traps(data):
    """A made-up market of pot.synth, whose meetings are all trading days known a year ahead, with the rows added
    that its generator never makes. The data must cover 1995 to 1997."""
    calendar = data.calendar
    traps = meetings(
        "1996-03-26",  # R5: the dropped day, a Tuesday
        "1995-07-04",  # R8: a Tuesday on which this calendar is closed
        "1997-05-30",  # R8: a Friday on which this calendar is closed
        "1995-12-25",  # R8: a Monday on which this calendar is closed
        "1996-08-17",  # R8: a Saturday
        "1996-08-25",  # R8: a Sunday
        ("1995-10-11", "1995-10-11"),  # R4: a Wednesday, made known on the day itself
        ("1996-11-07", "1996-11-08"),  # R4: a Thursday, entered in the list the day after
        ("1997-03-10", "1997-03-08"),  # R4: a Monday, made known on the Saturday before
        ("1997-06-17", "1997-06-13"),  # R4: a Tuesday, made known on the Friday before
        ("1997-09-09", "1997-09-04"),  # R4: a Tuesday, made known on the Thursday before
        "1995-02-14",  # a Tuesday and the Wednesday after it, the Wednesday twice
        "1995-02-15",
        "1995-02-15",
        calendar[0],  # the first date of the data has no day before it
        calendar[1],
        calendar[0] - pd.Timedelta(days=30),  # before the data
        calendar[-1] + pd.offsets.BDay(1),  # the first weekday after the data
        calendar[-1] + pd.offsets.BDay(2),
    )
    return data.replace(events={"fomc": pd.concat([data.events("fomc"), traps], ignore_index=True)})


# ---------------------------------------------------------------------------------------------------------------
# My own computation, and the code of the case
# ---------------------------------------------------------------------------------------------------------------


def my_weights(data):
    """One weight for every date of the calendar, worked out day by day from R1, R4, R5, R7 and R8."""
    calendar = data.calendar
    # R4: the first day on which each listed statement day was known. A day may be listed twice.
    known = data.events("fomc").groupby("date")["known_from"].min()
    weights = pd.Series(0.0, index=calendar)  # R8: every other day is 0, never empty
    for position in range(len(calendar) - 1):  # R8: the last date has no next trading day in the data, and stays 0
        today, tomorrow = calendar[position], calendar[position + 1]  # R1: day t and the trading day after it
        # R7: tomorrow is a listed statement day (a listed day on which the market is closed is never "tomorrow": R8);
        # R5: it is not the dropped one; R4: it was known at today's close.
        if tomorrow in known.index and tomorrow != DROPPED and known[tomorrow] <= today:
            weights.iloc[position] = 1.0
    return weights


def statement_days(data):
    """The same rules said the paper's way: the days whose return the strategy earns, the statement days themselves."""
    calendar = data.calendar
    days = set()
    for day, known in data.events("fomc").itertuples(index=False):
        if day in calendar and day != DROPPED:  # R8: the market is open that day; R5
            before = calendar.get_loc(day) - 1  # R1: the trading day before
            if before >= 0 and known <= calendar[before]:  # R4
                days.add(day)
    return sorted(days)


def code_weights(data):
    """The weights of the case's code, as in a run: the code sees only the series and the list that the spec
    declares, and the project checks the shape of what it returns."""
    if not (CASE / "signal.py").is_file():
        pytest.skip("the case has no code yet")
    return case_weights(SPEC, load_weights_function(CASE), case_view(SPEC, data))["mkt"]


@pytest.fixture(params=[MINE, CODE])
def weights(request):
    """Each hand-worked table is checked against my own computation and against the code of the case."""
    return my_weights if request.param == MINE else code_weights


def test_the_fields_are_the_ones_that_my_hand_worked_numbers_rely_on():
    # The market itself is traded and is its own benchmark; only the list of scheduled meetings is declared; the
    # paper's own years are 1995 to 2010; the measure is timing. The end-to-end numbers below are worked out for these.
    assert (SPEC.calendar, SPEC.traded, SPEC.benchmark, SPEC.events) == ("daily", ("mkt",), (("mkt", 1.0),), ("fomc",))
    assert [(item.name, item.lag) for item in SPEC.series] == [("mkt", 0)]
    assert (SPEC.judged, SPEC.sign) == ("timing", 1)
    assert (SPEC.sample_start_year, SPEC.sample_end_year, SPEC.publication_year) == (1995, 2010, 2015)


def held_days(weights):
    """The dates with a weight of 1, as text. Every other weight must be exactly 0 (R8)."""
    odd = weights[~weights.isin([0.0, 1.0])]
    assert odd.empty, f"{len(odd)} weights are neither 0 nor 1, the first on {odd.index[0].date()}: {odd.iloc[0]}"
    return [str(day.date()) for day in weights.index[weights == 1.0]]


def same(found, expected):
    """Equal on every date, exactly; an empty weight counts as a difference."""
    assert found.index.equals(expected.index)
    differ = expected.index[found.to_numpy(dtype=float) != expected.to_numpy(dtype=float)]
    first = ", ".join(f"{day.date()}: {found[day]} and not {expected[day]}" for day in differ[:6])
    assert len(differ) == 0, f"{len(differ)} dates differ, the first: {first}"


# ---------------------------------------------------------------------------------------------------------------
# R1 and R7: which day is held
# ---------------------------------------------------------------------------------------------------------------


def test_R1_R7_the_weight_is_one_on_the_trading_day_before_the_statement_day_and_on_no_other(weights):
    # Two weeks of June 1995, Monday the 5th to Friday the 16th. One meeting, its statement on Wednesday the 14th.
    # R7: day t is held when t+1 is the statement day, so the only weight of 1 is on Tuesday the 13th.
    # A position one day early would be Monday the 12th. One day late would be Wednesday the 14th itself: the
    # engine would then hold Thursday, the day after the statement, and miss the statement day.
    days = weekdays("1995-06-05", "1995-06-16")
    found = weights(market(days, meetings("1995-06-14")))
    #                         Mo   Tu   We   Th   Fr   Mo   Tu   We   Th   Fr
    assert found.tolist() == [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0]


def test_R1_the_day_before_is_the_trading_day_before_not_the_calendar_day(weights):
    # Monday 19 February 1996 is closed here. Statement days: Tuesday 20 February, Friday 1 March, Monday 4 March.
    # Before Tuesday the 20th the last trading day is Friday the 16th, four calendar days earlier.
    # Before Friday 1 March it is Thursday 29 February, in another month.
    # Before Monday 4 March it is Friday 1 March, which is itself a statement day.
    days = weekdays("1996-02-12", "1996-03-08", closed=["1996-02-19"])
    found = weights(market(days, meetings("1996-02-20", "1996-03-01", "1996-03-04")))
    assert held_days(found) == ["1996-02-16", "1996-02-29", "1996-03-01"]


def test_R7_the_first_date_of_the_data_is_held_when_the_second_is_a_statement_day(weights):
    # Statement days on the first date of the data (Monday 5 June 1995) and on the second (Tuesday the 6th).
    # The first has no day before it in the data, so it gives nothing. The second puts a 1 on the first date.
    days = weekdays("1995-06-05", "1995-06-16")
    found = weights(market(days, meetings("1995-06-05", "1995-06-06")))
    assert held_days(found) == ["1995-06-05"]


def test_R7_R8_two_statement_days_in_a_row_and_a_day_listed_twice(weights):
    # Statement days on Tuesday 21 and Wednesday 22 May 1996, the Wednesday twice in the list.
    # Monday the 20th is held for the Tuesday and Tuesday the 21st for the Wednesday. A day listed twice
    # still gets 1, not 2 (R8).
    days = weekdays("1996-05-13", "1996-05-24")
    found = weights(market(days, meetings("1996-05-21", "1996-05-22", "1996-05-22")))
    assert held_days(found) == ["1996-05-20", "1996-05-21"]


# ---------------------------------------------------------------------------------------------------------------
# R5: the dropped day
# ---------------------------------------------------------------------------------------------------------------


def test_R5_the_meeting_of_26_march_1996_gets_no_position(weights):
    # Monday 18 to Friday 29 March 1996. The list holds Thursday the 21st (made up) and Tuesday the 26th.
    # The Thursday puts a 1 on Wednesday the 20th. The 26th is the dropped day, so Monday the 25th stays 0.
    days = weekdays("1996-03-18", "1996-03-29")
    found = weights(market(days, meetings("1996-03-21", "1996-03-26")))
    #                         Mo   Tu   We   Th   Fr   Mo   Tu   We   Th   Fr
    assert found.tolist() == [0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]


def test_R5_the_days_next_to_the_dropped_day_are_not_dropped(weights):
    # Statement days on Monday 25, Tuesday 26 and Wednesday 27 March 1996.
    # Friday the 22nd is held for the Monday. Monday the 25th is not held, because the 26th is dropped.
    # Tuesday the 26th is held for the Wednesday: it is the statement of the 26th that is dropped, not the
    # weight dated the 26th.
    days = weekdays("1996-03-18", "1996-03-29")
    found = weights(market(days, meetings("1996-03-25", "1996-03-26", "1996-03-27")))
    assert held_days(found) == ["1996-03-22", "1996-03-26"]


def test_R5_the_dropped_day_is_dropped_whatever_the_trading_day_before_it_is(weights):
    # The same two weeks with Monday 25 March closed. The trading day before the 26th is then Friday the 22nd,
    # and it is not held: the rule drops the statement of the 26th, it does not name the day before it.
    # The made-up statement of Thursday the 21st still puts a 1 on Wednesday the 20th.
    days = weekdays("1996-03-18", "1996-03-29", closed=["1996-03-25"])
    found = weights(market(days, meetings("1996-03-21", "1996-03-26")))
    assert held_days(found) == ["1996-03-20"]


@pytest.mark.parametrize(
    "first, last, statement, day_before",
    [
        ("1997-03-17", "1997-03-28", "1997-03-26", "1997-03-25"),  # a Wednesday and the Tuesday before
        ("2002-03-18", "2002-03-29", "2002-03-26", "2002-03-25"),  # a Tuesday and the Monday before
        ("2019-03-18", "2019-03-29", "2019-03-26", "2019-03-25"),
    ],
)
def test_R5_the_same_day_of_another_year_is_not_dropped(weights, first, last, statement, day_before):
    found = weights(market(weekdays(first, last), meetings(statement)))
    assert held_days(found) == [day_before]


# The statement days of the paper's own table of scheduled meetings from 1994 to March 2011 (p. 56), all 138,
# also the six that the paper leaves out: the five before September 1994 and 26 March 1996.
TABLE_B1 = """
1994: 02-04 03-22 05-17 07-06 08-16 09-27 11-15 12-20
1995: 02-01 03-28 05-23 07-06 08-22 09-26 11-15 12-19
1996: 01-31 03-26 05-21 07-03 08-20 09-24 11-13 12-17
1997: 02-05 03-25 05-20 07-02 08-19 09-30 11-12 12-16
1998: 02-04 03-31 05-19 07-01 08-18 09-29 11-17 12-22
1999: 02-03 03-30 05-18 06-30 08-24 10-05 11-16 12-21
2000: 02-02 03-21 05-16 06-28 08-22 10-03 11-15 12-19
2001: 01-31 03-20 05-15 06-27 08-21 10-02 11-06 12-11
2002: 01-30 03-19 05-07 06-26 08-13 09-24 11-06 12-10
2003: 01-29 03-18 05-06 06-25 08-12 09-16 10-28 12-09
2004: 01-28 03-16 05-04 06-30 08-10 09-21 11-10 12-14
2005: 02-02 03-22 05-03 06-30 08-09 09-20 11-01 12-13
2006: 01-31 03-28 05-10 06-29 08-08 09-20 10-25 12-12
2007: 01-31 03-21 05-09 06-28 08-07 09-18 10-31 12-11
2008: 01-30 03-18 04-30 06-25 08-05 09-16 10-29 12-16
2009: 01-28 03-18 04-29 06-24 08-12 09-23 11-04 12-16
2010: 01-27 03-16 04-28 06-23 08-10 09-21 11-03 12-14
2011: 01-26 03-15
"""


def paper_statement_days():
    days = []
    for line in TABLE_B1.split("\n"):
        if line:
            year, rest = line.split(":")
            days += [f"{year}-{month_day}" for month_day in rest.split()]
    return days


def test_R5_R9_the_papers_own_list_of_meetings_gives_137_positions(weights):
    # The 138 statement days of the paper's table on the made-up calendar of pot.synth for 1994 to 2011. All of
    # them are trading days of that calendar, and no two are less than 24 trading days apart.
    # R5 drops one, so 137 days are held, each the trading day before a statement day.
    # By year: 8 in every year from 1994 to 2010 except 1996, which has 7, and 2 in 2011.
    # The five statement days before September 1994 are held: the code drops only 26 March 1996 by name (R5, A5).
    # From September 1994 to March 2011 that leaves 3 + 7 + 15 x 8 + 2 = 132, the number of meetings that the
    # paper's table of results gives for daily closes (p. 37, column 4). 127 of them are in 1995 to 2010.
    listed = paper_statement_days()
    assert len(listed) == 138
    calendar = trading_calendar(1994, 2011)
    found = weights(market(calendar, meetings(*listed)))
    held = pd.DatetimeIndex(held_days(found))
    expected = calendar[calendar.get_indexer(pd.DatetimeIndex([day for day in listed if day != "1996-03-26"])) - 1]
    assert list(held) == list(expected)
    per_year = pd.Series(1, index=held).groupby(held.year).sum().to_dict()
    assert per_year == {**dict.fromkeys(range(1994, 2011), 8), 1996: 7, 2011: 2}
    assert len(held) == 137
    first_five = [str(day.date()) for day in held[:5]]
    assert first_five == ["1994-02-03", "1994-03-21", "1994-05-16", "1994-07-05", "1994-08-15"]
    assert len(held[held >= "1994-09-01"]) == 132
    assert len(held[(held.year >= 1995) & (held.year <= 2010)]) == 127
    assert found["1996-03-25"] == 0.0 and found["1996-01-30"] == 1.0 and found["1996-05-20"] == 1.0
    assert found["2011-01-25"] == 1.0 and found["2011-03-14"] == 1.0


# ---------------------------------------------------------------------------------------------------------------
# R8: closed days, and what the weight is when there is nothing to hold
# ---------------------------------------------------------------------------------------------------------------


def test_R8_a_statement_day_on_which_the_market_is_closed_gets_no_position(weights):
    # June 1995 from Monday the 5th, with Thursday the 15th closed. The list holds the closed Thursday, Saturday
    # the 17th, Sunday the 25th, and one ordinary statement day, Wednesday the 28th.
    # R8: a listed day on which the market is closed gives no position. So Wednesday the 14th, Friday the 16th
    # and Friday the 23rd stay 0: the meeting is not moved to the next trading day, and the last trading day
    # before a closed day is not held either. Only Tuesday the 27th is held.
    days = weekdays("1995-06-05", "1995-06-30", closed=["1995-06-15"])
    found = weights(market(days, meetings("1995-06-15", "1995-06-17", "1995-06-25", "1995-06-28")))
    assert held_days(found) == ["1995-06-27"]


def test_R8_with_no_meeting_in_the_list_every_weight_is_zero(weights):
    # The market series begins long before the list of meetings does.
    days = weekdays("1950-01-02", "1950-03-31")
    found = weights(market(days, meetings()))
    assert found.tolist() == [0.0] * len(days)


def test_R8_the_weight_is_zero_before_the_first_meeting_after_the_last_and_on_the_last_date(weights):
    # November 1977 to March 1978. The list begins with Tuesday 28 February 1978 and holds Tuesday 21 March,
    # and also Monday 3 April, the first weekday after the data end on Friday 31 March.
    # The Mondays 27 February and 20 March are held. Every date before and after is 0 and not empty (R8),
    # the last date too: the data do not say what the next trading day is.
    days = weekdays("1977-11-01", "1978-03-31")
    found = weights(market(days, meetings("1978-02-28", "1978-03-21", "1978-04-03")))
    assert held_days(found) == ["1978-02-27", "1978-03-20"]
    assert found.iloc[0] == 0.0 and found.iloc[-1] == 0.0


# ---------------------------------------------------------------------------------------------------------------
# R4: only meetings that were known at the close, and only scheduled ones
# ---------------------------------------------------------------------------------------------------------------


def test_R4_a_meeting_that_was_not_known_at_the_close_before_gets_no_position(weights):
    # Monday 8 April to Friday 17 May 1996. Five listed statement days:
    #   Tuesday 16 April, made known on that very day (a surprise): Monday the 15th is not held.
    #   Wednesday 24 April, entered in the list on the 25th: Tuesday the 23rd is not held.
    #   Monday 6 May, made known on Saturday the 4th: at the close of Friday the 3rd it was not known.
    #   Monday 13 May, made known on Thursday the 9th: known at the close of Friday the 10th, which is held.
    #   Wednesday 15 May, known long before: Tuesday the 14th is held.
    days = weekdays("1996-04-08", "1996-05-17")
    fomc = meetings(
        ("1996-04-16", "1996-04-16"),
        ("1996-04-24", "1996-04-25"),
        ("1996-05-06", "1996-05-04"),
        ("1996-05-13", "1996-05-09"),
        "1996-05-15",
    )
    assert held_days(weights(market(days, fomc))) == ["1996-05-10", "1996-05-14"]


def test_R4_a_meeting_made_known_on_day_t_itself_counts_as_known_at_its_close(weights):
    # Wednesday 1 May 1996, made known on Tuesday 30 April. R4 asks that the date was known at the close of day
    # t. The engine's lists say on which day a meeting became known, and the engine counts it as known on that
    # day (cut_after, days_to_event). So Tuesday the 30th is held.
    # This is the one test here that rests on the engine's convention and not on a sentence of the paper.
    days = weekdays("1996-04-22", "1996-05-03")
    found = weights(market(days, meetings(("1996-05-01", "1996-04-30"))))
    assert held_days(found) == ["1996-04-30"]


def test_R4_a_meeting_of_the_unscheduled_list_is_not_traded(weights):
    # The public data hold a second list, of unscheduled meetings, which the case does not declare. October
    # 1998: a made-up scheduled statement on Wednesday the 28th, and Thursday the 15th in the unscheduled list
    # (a day that the paper names as unscheduled, p. 6, footnote 8), known only on the day.
    # Tuesday the 27th is held. Wednesday the 14th is not.
    days = weekdays("1998-10-05", "1998-10-30")
    data = market(days, meetings("1998-10-28"), fomc_unscheduled=meetings(("1998-10-15", "1998-10-15")))
    assert held_days(weights(data)) == ["1998-10-27"]


def test_R4_the_unscheduled_list_changes_nothing_when_the_code_is_handed_it():
    # The same month, but the code is called on the whole data, unscheduled list and all, as nothing in a run does.
    # Code that trades that list when it can see it puts a 1 on Wednesday the 14th.
    if not (CASE / "signal.py").is_file():
        pytest.skip("the case has no code yet")
    days = weekdays("1998-10-05", "1998-10-30")
    data = market(days, meetings("1998-10-28"), fomc_unscheduled=meetings(("1998-10-15", "1998-10-15")))
    found = load_weights_function(CASE)(data)
    assert held_days(found.astype(float)) == ["1998-10-27"]


def test_R4_cutting_the_data_off_changes_no_earlier_weight():
    # The project's own check for a look into the future, on a list that has what the made-up lists of pot.synth
    # lack: meetings made known late. cut_after removes what was not known on the cut date. Code that trades a
    # meeting before it was known gives another weight on the day before it once the later data are gone.
    data = with_traps(make_market(4, 1995, 1997, events=("fomc",)))
    whole = code_weights(data)
    calendar = data.calendar
    # The cuts: the trading day before each meeting that was made known late, some days around them, the day
    # before the dropped day, and the trading day before each of the first eight statement days that count.
    late = ["1995-10-10", "1995-10-11", "1996-11-06", "1997-03-07", "1997-06-12", "1997-06-16", "1997-09-03"]
    eves = calendar[calendar.get_indexer(pd.DatetimeIndex(statement_days(data)[:8])) - 1]
    for cut in [*map(pd.Timestamp, [*late, "1996-03-25"]), *eves]:
        until_cut = code_weights(cut_after(data, cut))[:cut]
        try:
            same(until_cut, whole[:cut])
        except AssertionError as error:
            raise AssertionError(f"with the data cut off after {cut.date()}: {error}") from None


# ---------------------------------------------------------------------------------------------------------------
# One table with everything at once
# ---------------------------------------------------------------------------------------------------------------


def test_one_table_with_every_kind_of_meeting_at_once(weights):
    # February to May 1996, with three closed days: Monday 19 February, Friday 5 April, Monday 27 May.
    days = weekdays("1996-02-01", "1996-05-31", closed=["1996-02-19", "1996-04-05", "1996-05-27"])
    fomc = meetings(
        "1995-12-19",  # before the data: nothing
        "1996-02-01",  # Thursday, the first date of the data: no day before it, nothing
        "1996-02-07",  # Wednesday: Tuesday 6 February is held
        "1996-02-20",  # Tuesday after the closed Monday: Friday 16 February is held
        "1996-03-01",  # Friday: Thursday 29 February is held
        "1996-03-11",  # Monday: Friday 8 March is held
        "1996-03-26",  # Tuesday, the dropped day (R5): Monday 25 March is not held
        "1996-04-05",  # Friday, closed (R8): Thursday 4 April is not held, and nothing is moved to Monday the 8th
        ("1996-04-16", "1996-04-16"),  # Tuesday, a surprise (R4): Monday 15 April is not held
        "1996-04-20",  # Saturday (R8): Friday 19 April is not held
        "1996-04-28",  # Sunday (R8): Friday 26 April is not held
        ("1996-05-01", "1996-04-29"),  # Wednesday, made known on the Monday: Tuesday 30 April is held
        ("1996-05-06", "1996-05-04"),  # Monday, made known on the Saturday: Friday 3 May is not held
        ("1996-05-13", "1996-05-09"),  # Monday, made known on the Thursday: Friday 10 May is held
        "1996-05-21",  # Tuesday: Monday 20 May is held
        "1996-05-22",  # Wednesday, twice in the list: Tuesday 21 May is held, with a weight of 1
        "1996-05-22",
        "1996-05-31",  # Friday, the last date of the data: Thursday 30 May is held
        "1996-06-03",  # Monday, the first weekday after the data: the last date is not held (R8)
    )
    found = weights(market(days, fomc))
    assert held_days(found) == [
        "1996-02-06", "1996-02-16", "1996-02-29", "1996-03-08", "1996-04-30", "1996-05-10", "1996-05-20", "1996-05-21",
        "1996-05-30",
    ]  # fmt: skip


# ---------------------------------------------------------------------------------------------------------------
# R9: the same rule in every year
# ---------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "first, last, statement, day_before",
    [
        ("1965-03-08", "1965-03-19", "1965-03-16", "1965-03-15"),  # long before the paper's sample
        ("1983-03-21", "1983-04-01", "1983-03-29", "1983-03-28"),  # before it
        ("2011-04-18", "2011-04-29", "2011-04-27", "2011-04-26"),  # just after it
        ("2024-07-22", "2024-08-02", "2024-07-31", "2024-07-30"),  # after publication
        ("2031-03-10", "2031-03-21", "2031-03-19", "2031-03-18"),
    ],
)
def test_R9_a_statement_day_outside_the_papers_sample_is_held_like_any_other(
    weights, first, last, statement, day_before
):
    found = weights(market(weekdays(first, last), meetings(statement)))
    assert held_days(found) == [day_before]


# ---------------------------------------------------------------------------------------------------------------
# Larger made-up markets: the code against my computation, date by date
# ---------------------------------------------------------------------------------------------------------------


def test_my_two_computations_agree():
    # Day by day (the weight of each date) and meeting by meeting (the days whose return is earned).
    for seed in (1, 2, 3):
        data = with_traps(make_market(seed, 1994, 1999, events=("fomc",)))
        earned = my_weights(data).shift(1).iloc[1:]
        assert held_days(earned) == [str(day.date()) for day in statement_days(data)]


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_the_code_gives_my_weights_on_a_made_up_market_date_by_date(seed):
    data = with_traps(make_market(seed, 1990, 2000, events=("fomc",)))
    expected = my_weights(data)
    assert 70 <= expected.sum() <= 100  # about 8 a year for 11 years, and the rows added above
    same(code_weights(data), expected)


def test_R2_the_weights_do_not_depend_on_any_return():
    # The position depends on dates only (R2). The same calendar and the same meetings with other returns must
    # give the same weights: other numbers, every statement day a loss, every statement day a gain, no return
    # at all on the statement days, no return at all after the first year.
    data = with_traps(make_market(7, 1995, 1997, events=("fomc",)))
    expected = code_weights(data)  # the code's own answer: this test is about the returns and nothing else
    table = table_of(data)
    on_statement_days = table.index.isin(statement_days(data))
    assert on_statement_days.sum() > 20
    variants = {
        "other numbers": -3.0 * table["mkt"] + 0.002,
        "a loss on every statement day": table["mkt"].where(~on_statement_days, -0.02),
        "a gain on every statement day": table["mkt"].where(~on_statement_days, 0.02),
        "no return on statement days": table["mkt"].where(~on_statement_days),
        "no return after 1995": table["mkt"].where(table.index.year == 1995),
        "every return zero": table["mkt"] * 0.0,
    }
    for name, returns in variants.items():
        try:
            same(code_weights(data.replace(table.assign(mkt=returns))), expected)
        except AssertionError as error:
            raise AssertionError(f"with {name}: {error}") from None


def test_later_dates_in_the_data_change_no_earlier_weight():
    # The same market with and without its last two years. Only the last date of the shorter one may differ,
    # because there the shorter data do not say what the next trading day is.
    long = with_traps(make_market(5, 1995, 1999, events=("fomc",)))
    table = table_of(long)
    short = MarketData(table[table.index.year <= 1997], "daily", {"fomc": long.events("fomc")})
    in_short, in_long = code_weights(short), code_weights(long)
    same(in_short.iloc[:-1], in_long[in_short.index].iloc[:-1])


# ---------------------------------------------------------------------------------------------------------------
# End to end: from the weights to the returns that are judged
# ---------------------------------------------------------------------------------------------------------------


def quarter():
    """February to April 1996, every weekday open: 21 + 21 + 22 = 64 dates. Five listed statement days, made up
    except 26 March. Every day returns 0.001, except the five statement days."""
    days = weekdays("1996-02-01", "1996-04-30")
    special = {"1996-02-14": 0.020, "1996-03-12": -0.010, "1996-03-26": 0.050, "1996-04-10": 0.030, "1996-04-24": 0.004}
    returns = pd.Series(0.001, index=days)
    returns[pd.to_datetime(list(special))] = list(special.values())
    return market(days, meetings(*special), returns)


def check_the_quarter(run):
    # The first date earns nothing, so there are 63 periods, Friday 2 February to Tuesday 30 April.
    held = run.held["mkt"]
    assert len(held) == 63 and str(held.index[0].date()) == "1996-02-02" and str(held.index[-1].date()) == "1996-04-30"
    # The strategy is in the market on four statement days. 26 March is dropped (R5).
    assert held_days(held) == ["1996-02-14", "1996-03-12", "1996-04-10", "1996-04-24"]
    # It earns the return of those four days and nothing on the other 59.
    strategy = run.periods["strategy"]
    earned = {str(day.date()): value for day, value in strategy[strategy != 0.0].items()}
    by_hand = {"1996-02-14": 0.020, "1996-03-12": -0.010, "1996-04-10": 0.030, "1996-04-24": 0.004}
    assert earned == pytest.approx(by_hand)
    assert run.periods["benchmark"].sum() == pytest.approx(58 * 0.001 + 0.020 - 0.010 + 0.050 + 0.030 + 0.004)
    # Timing: the average weight of the paper's own years is 4 days of 63 (all of 1996 lies in 1995 to 2010),
    # and each day is judged by (weight - 4/63) x return.
    share = 4 / 63
    assert run.w_bar["mkt"] == pytest.approx(share)
    judged = run.periods["judged"]
    assert judged["1996-02-14"] == pytest.approx((1 - share) * 0.020)
    assert judged["1996-03-12"] == pytest.approx((1 - share) * -0.010)
    assert judged["1996-03-26"] == pytest.approx(-share * 0.050)  # the dropped day: out of the market
    assert judged["1996-03-27"] == pytest.approx(-share * 0.001)  # an ordinary day
    # Months: February lacks its first date, so only March and April are whole.
    # March: 19 ordinary days, 12 March and 26 March. The market earns 0.019 - 0.010 + 0.050 = 0.059, the
    # strategy -0.010.
    # April: 20 ordinary days, 10 April and 24 April. The market earns 0.020 + 0.030 + 0.004 = 0.054, the
    # strategy 0.030 + 0.004 = 0.034.
    monthly = run.monthly.set_index("yyyymm")
    assert monthly.index.tolist() == [199603, 199604]
    assert monthly["benchmark"].tolist() == pytest.approx([0.059, 0.054])
    assert monthly["strategy"].tolist() == pytest.approx([-0.010, 0.034])
    assert monthly["ret_ls"].tolist() == pytest.approx([-0.010 - share * 0.059, 0.034 - share * 0.054])


def test_end_to_end_the_engine_alone_on_weights_written_by_hand():
    # The engine's part on weights that I supply: 1 on the trading day before each of the four statement days
    # that count. It needs no code of the case, so it checks my hand-worked numbers against the engine.
    data = quarter()
    by_hand = pd.Series(0.0, index=data.calendar)
    by_hand[pd.to_datetime(["1996-02-13", "1996-03-11", "1996-04-09", "1996-04-23"])] = 1.0
    same(my_weights(data), by_hand)
    check_the_quarter(run_weights(SPEC, by_hand, data.series("mkt")))


def test_end_to_end_the_whole_case_earns_the_hand_worked_returns():
    if not (CASE / "signal.py").is_file():
        pytest.skip("the case has no code yet")
    check_the_quarter(run_market_case(CASE, quarter()))


def test_end_to_end_on_a_long_made_up_market_the_strategy_earns_the_statement_days_and_nothing_else(weights):
    data = with_traps(make_market(3, 1994, 2012, events=("fomc",)))
    returns = data.series("mkt")
    run = run_weights(SPEC, weights(data), returns)
    days = statement_days(data)
    held = run.held["mkt"]
    assert held.index.equals(data.calendar[1:])
    assert held_days(held) == [str(day.date()) for day in days]
    on_statement_days = returns.index.isin(days)
    assert run.periods["strategy"].equals(returns.where(on_statement_days, 0.0)[held.index].rename("strategy"))
    # The average weight is taken over 1995 to 2010 only, and used unchanged in the other years.
    own = (held.index.year >= 1995) & (held.index.year <= 2010)
    share = sum(1995 <= day.year <= 2010 for day in days) / own.sum()
    assert run.w_bar["mkt"] == pytest.approx(share, rel=1e-12)
    assert np.allclose(run.periods["judged"], (held - share) * returns[held.index], rtol=0, atol=1e-12)


def test_end_to_end_the_whole_case_gives_the_returns_of_my_weights_on_a_long_made_up_market():
    if not (CASE / "signal.py").is_file():
        pytest.skip("the case has no code yet")
    data = with_traps(make_market(3, 1994, 2012, events=("fomc",)))
    mine = run_weights(SPEC, my_weights(data), data.series("mkt"))
    whole = run_market_case(CASE, data)
    assert whole.held.equals(mine.held)
    assert whole.periods.equals(mine.periods)
    assert whole.monthly.equals(mine.monthly)
    assert whole.w_bar == mine.w_bar


# ---------------------------------------------------------------------------------------------------------------
# Added in stage two, with the code at hand: each test catches a wrong version that every test above let through
# ---------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "first, last, statement, held",
    [
        ("1968-12-09", "1968-12-20", "1968-12-17", ["1968-12-16"]),  # a Tuesday and the Monday before
        ("1979-09-10", "1979-09-21", "1979-09-18", ["1979-09-17"]),  # a Tuesday
        ("1979-10-01", "1979-10-12", "1979-10-06", []),  # a Saturday: no position by R8, not because it is dropped
        ("1990-12-10", "1990-12-21", "1990-12-18", ["1990-12-17"]),  # a Tuesday
    ],
)
def test_R5_the_four_earlier_days_that_the_paper_leaves_out_are_not_dropped(weights, first, last, statement, held):
    # The paper leaves out four meetings before 1994 as well (p. 5, footnote 5). R5 lets the code drop 26 March 1996
    # and no other date by name, so these are treated like any other listed meeting.
    # Caught: code that also drops the paper's four earlier dates.
    assert held_days(weights(market(weekdays(first, last), meetings(statement)))) == held


def test_R1_the_trading_day_before_may_lie_in_the_year_before(weights):
    # Monday 1 January 1996 is closed here. Statement on Tuesday the 2nd, known since 1 December 1995: the trading
    # day before is Friday 29 December 1995. Caught: code that looks for the day before within the same year.
    days = weekdays("1995-12-18", "1996-01-12", closed=["1995-12-25", "1996-01-01"])
    assert held_days(weights(market(days, meetings(("1996-01-02", "1995-12-01"))))) == ["1995-12-29"]


def test_R1_the_trading_day_before_may_be_many_calendar_days_earlier(weights):
    # The whole week of Monday 9 to Friday 13 June 1997 is closed (made up). Statement on Monday the 16th: the
    # trading day before is Friday the 6th, ten calendar days earlier, and it is held.
    # Caught: code that accepts a day before only if it lies within a few calendar days.
    days = weekdays("1997-06-02", "1997-06-27", closed=pd.date_range("1997-06-09", "1997-06-13"))
    assert held_days(weights(market(days, meetings("1997-06-16")))) == ["1997-06-06"]


def test_R4_a_day_listed_twice_counts_from_the_first_time_it_was_known(weights):
    # Wednesday 22 May 1996 stands in the list twice: made known on Monday the 20th, and again on the 22nd itself.
    # R4 asks whether the date was already known at the close of Tuesday the 21st. It was, so the 21st is held.
    # Friday the 24th stands there twice too, both times made known too late: Thursday the 23rd is not held.
    # Caught: code that keeps the last of two rows with the same date.
    days = weekdays("1996-05-13", "1996-05-31")
    fomc = meetings(
        ("1996-05-22", "1996-05-20"),
        ("1996-05-22", "1996-05-22"),
        ("1996-05-24", "1996-05-24"),
        ("1996-05-24", "1996-05-27"),
    )
    assert held_days(weights(market(days, fomc))) == ["1996-05-21"]


def test_R4_an_unscheduled_meeting_is_not_traded_even_if_it_was_known_ahead():
    # As in the test of the unscheduled list above, but Thursday 15 October 1998 was known from Monday the 12th.
    # So only the rule that unscheduled meetings are no events keeps Wednesday the 14th at 0, and not the day on
    # which the meeting became known. The code is called on the whole data, which a run never does.
    # Caught: code that adds the unscheduled list when it can see it and asks for known_from correctly.
    days = weekdays("1998-10-05", "1998-10-30")
    data = market(days, meetings("1998-10-28"), fomc_unscheduled=meetings(("1998-10-15", "1998-10-12")))
    assert held_days(load_weights_function(CASE)(data).astype(float)) == ["1998-10-27"]
