"""The breaker's tests for mcconnell2008. Stage one: written from spec.yaml and the paper, before any code existed.

The case holds the whole market for the returns of four trading days at every change of month: the last
trading day of the old month and the first three of the new one (R2, R3). On every other day it holds bills
(R5). The engine holds the weight of a row on the NEXT row, so for a row the rule reads (R4):

    weight 1 if the next trading day is the last of its month or one of the first three of its month,
    weight 0 otherwise.

The trading days are the dates of the data and nothing else, Saturday sessions included, and no return enters
the decision (R6).

What is here:

- expected_weights: my own computation of the weights from these rules, on nothing but the dates;
- two calendars written out day by day, FIRST_MONTHS and YEAR_END, with the weight of every row worked out
  by hand;
- longer made-up calendars on which the case must give the weights of my computation;
- tests that no weight moves when returns change or are not yet known;
- two examples in which the returns of the strategy are worked out by hand. They run through the engine with
  my weights, which passes before any code exists, and through the whole case.

The weight on the last row of a table is never checked: the day it would be held on is not in the data.
The tests that call the case's code are skipped while there is no signal.py.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pot.market.data import MarketData, case_view, cut_after, poison_after
from pot.market.engine import run_weights
from pot.market.runner import case_weights, load_weights_function, run_market_case
from pot.market.spec import load_market_spec
from pot.synth.market import make_market

CASE = Path(__file__).parent
SPEC = load_market_spec(CASE / "spec.yaml")
needs_code = pytest.mark.skipif(not (CASE / "signal.py").is_file(), reason="no signal.py yet: this test waits for the code")

# ---- two calendars, day by day ----
#
# One line per trading day: the date, the weight on that row, the day of the week, and my working.
# A row's weight is about the NEXT row. "-" stands on the last row, where nothing is fixed.

# The first two months of a series that begins on the first trading day of July 1926. The exchange trades on
# Saturdays. Closed here: Saturday 3 July and Monday 5 July. July has 25 trading days and August 26.
FIRST_MONTHS = """
1926-07-01 1  Thu  first row of the data, 1st trading day of July; the next row is the 2nd
1926-07-02 1  Fri  2nd; the next row, Tuesday, is the 3rd
1926-07-06 0  Tue  3rd; the next row is the 4th
1926-07-07 0  Wed
1926-07-08 0  Thu
1926-07-09 0  Fri
1926-07-10 0  Sat  a Saturday session
1926-07-12 0  Mon
1926-07-13 0  Tue
1926-07-14 0  Wed
1926-07-15 0  Thu
1926-07-16 0  Fri
1926-07-17 0  Sat
1926-07-19 0  Mon
1926-07-20 0  Tue
1926-07-21 0  Wed
1926-07-22 0  Thu
1926-07-23 0  Fri
1926-07-24 0  Sat
1926-07-26 0  Mon
1926-07-27 0  Tue
1926-07-28 0  Wed
1926-07-29 0  Thu  the next row is the last but one
1926-07-30 1  Fri  last but one; the next row, a Saturday session, is the last of July
1926-07-31 1  Sat  last of July; the next row is the 1st of August
1926-08-02 1  Mon  1st of August; the next row is the 2nd
1926-08-03 1  Tue  2nd; the next row is the 3rd
1926-08-04 0  Wed  3rd; the next row is the 4th
1926-08-05 0  Thu
1926-08-06 0  Fri
1926-08-07 0  Sat
1926-08-09 0  Mon
1926-08-10 0  Tue
1926-08-11 0  Wed
1926-08-12 0  Thu
1926-08-13 0  Fri
1926-08-14 0  Sat
1926-08-16 0  Mon
1926-08-17 0  Tue
1926-08-18 0  Wed
1926-08-19 0  Thu
1926-08-20 0  Fri
1926-08-21 0  Sat
1926-08-23 0  Mon
1926-08-24 0  Tue
1926-08-25 0  Wed
1926-08-26 0  Thu
1926-08-27 0  Fri
1926-08-28 0  Sat  the next row is the last but one
1926-08-30 1  Mon  last but one; the next row is the last of August
1926-08-31 -  Tue  last row of the data
"""

# Three months around the end of the paper's own years. Monday to Friday. Closed here: 24 November,
# 26 December, 2 January and 16 January. December ends on a Saturday, so its last trading day is the 30th,
# and the first trading day of January is the 3rd. November and December have 21 trading days, January 20.
YEAR_END = """
2005-11-01 1  Tue  first row of the data, 1st trading day of November; the next row is the 2nd
2005-11-02 1  Wed  2nd; the next row is the 3rd
2005-11-03 0  Thu  3rd; the next row is the 4th
2005-11-04 0  Fri
2005-11-07 0  Mon
2005-11-08 0  Tue
2005-11-09 0  Wed
2005-11-10 0  Thu
2005-11-11 0  Fri
2005-11-14 0  Mon
2005-11-15 0  Tue
2005-11-16 0  Wed
2005-11-17 0  Thu
2005-11-18 0  Fri
2005-11-21 0  Mon
2005-11-22 0  Tue
2005-11-23 0  Wed
2005-11-25 0  Fri
2005-11-28 0  Mon  the next row is the last but one
2005-11-29 1  Tue  last but one; the next row is the last of November
2005-11-30 1  Wed  last of November; the next row is the 1st of December
2005-12-01 1  Thu  1st of December; the next row is the 2nd
2005-12-02 1  Fri  2nd; the next row, Monday, is the 3rd
2005-12-05 0  Mon  3rd; the next row is the 4th
2005-12-06 0  Tue
2005-12-07 0  Wed
2005-12-08 0  Thu
2005-12-09 0  Fri
2005-12-12 0  Mon
2005-12-13 0  Tue
2005-12-14 0  Wed
2005-12-15 0  Thu
2005-12-16 0  Fri
2005-12-19 0  Mon
2005-12-20 0  Tue
2005-12-21 0  Wed
2005-12-22 0  Thu
2005-12-23 0  Fri
2005-12-27 0  Tue
2005-12-28 0  Wed  the next row is the last but one
2005-12-29 1  Thu  last but one; the next row, Friday 30, is the last of December
2005-12-30 1  Fri  last of December and of the year; the next row, 3 January, is the 1st of January
2006-01-03 1  Tue  1st of January; the next row is the 2nd
2006-01-04 1  Wed  2nd; the next row is the 3rd
2006-01-05 0  Thu  3rd; the next row is the 4th
2006-01-06 0  Fri
2006-01-09 0  Mon
2006-01-10 0  Tue
2006-01-11 0  Wed
2006-01-12 0  Thu
2006-01-13 0  Fri
2006-01-17 0  Tue
2006-01-18 0  Wed
2006-01-19 0  Thu
2006-01-20 0  Fri
2006-01-23 0  Mon
2006-01-24 0  Tue
2006-01-25 0  Wed
2006-01-26 0  Thu
2006-01-27 0  Fri  the next row is the last but one
2006-01-30 1  Mon  last but one; the next row is the last of January
2006-01-31 -  Tue  last row of the data
"""


def read_table(text):
    """The dates of a table, and the weight of every row but the last."""
    lines = [line.split() for line in text.strip().splitlines()]
    days = pd.DatetimeIndex([pd.Timestamp(line[0]) for line in lines])
    assert [day.day_name()[:3] for day in days] == [line[2] for line in lines], "a weekday in the table is wrong"
    assert lines[-1][1] == "-"
    return days, [float(line[1]) for line in lines[:-1]]


# ---- my own computation, and how made-up data is built ----


def expected_weights(days):
    """My reading of R2 to R6 in plain steps, from the dates alone: one weight per row, without the last row.

    The four days are, in every calendar month that has dates, its first three dates and its last one.
    A row has weight 1 when the row after it is one of them.
    """
    by_month = {}
    for day in days:
        by_month.setdefault((day.year, day.month), []).append(day)
    four_days = set()
    for dates in by_month.values():
        four_days.update(dates[:3])  # Days +1, +2 and +3
        four_days.add(dates[-1])  # Day -1 of the month that follows
    return [1.0 if tomorrow in four_days else 0.0 for tomorrow in days[1:]]


def ramp(days):
    """Row 1 earns 0.0001, row 2 earns 0.0002 and so on: every day has a return of its own, and sums are easy."""
    return np.arange(1, len(days) + 1) / 10_000


def market(days, returns=None):
    """Made-up data as the project's tests build it: one table of returns on the given dates."""
    values = ramp(days) if returns is None else returns
    return MarketData(pd.DataFrame({"mkt": np.asarray(values, dtype=float)}, index=pd.DatetimeIndex(days)), "daily")


def open_days(first, last, saturdays=False, closed=()):
    """A made-up trading calendar: Monday to Friday, or to Saturday, without the closed days."""
    closed = set(pd.to_datetime(list(closed)))
    last_day_of_week = 5 if saturdays else 4
    return pd.DatetimeIndex([day for day in pd.date_range(first, last) if day.day_of_week <= last_day_of_week and day not in closed])


def weights_of(data):
    """The case's weights, asked for as the engine asks: the code sees only what spec.yaml declares."""
    return case_weights(SPEC, load_weights_function(CASE), case_view(SPEC, data))["mkt"]


def assert_rows(weights, expected):
    """Every given row against its expected weight. The message names the first dates that differ."""
    assert len(weights) == len(expected)
    wrong = [
        f"{day.date()} {day.day_name()[:3]}: {got} instead of {want}"
        for day, got, want in zip(weights.index, weights.tolist(), expected)
        if not got == want  # an empty weight is wrong too
    ]
    assert not wrong, f"{len(wrong)} of {len(expected)} rows differ. The first: " + "; ".join(wrong[:8])


def assert_days(weights, expected_by_day):
    assert_rows(weights[pd.to_datetime(list(expected_by_day))], list(expected_by_day.values()))


# ---- what passes before any code exists ----


def test_the_fields_of_the_spec_that_stage_one_checked_against_the_paper():
    # The returns worked out by hand below rest on these fields, the year of publication apart. If one of
    # them is changed, those numbers have to be worked out again.
    assert (SPEC.calendar, SPEC.traded, SPEC.benchmark) == ("daily", ("mkt",), (("mkt", 1.0),))
    assert [(need.name, need.lag) for need in SPEC.series] == [("mkt", 0)]
    assert SPEC.events == ()
    assert (SPEC.judged, SPEC.sign) == ("timing", 1)
    assert (SPEC.sample_start_year, SPEC.sample_end_year, SPEC.publication_year) == (1926, 2005, 2008)


@pytest.mark.parametrize("text, ones", [(FIRST_MONTHS, 7), (YEAR_END, 11)])
def test_my_computation_gives_the_tables_worked_out_by_hand(text, ones):
    days, by_hand = read_table(text)
    assert expected_weights(days) == by_hand
    assert sum(by_hand) == ones


# ---- the weights, row by row ----


@needs_code
def test_R4_R6_the_first_two_months_of_the_data_with_saturday_sessions_row_by_row():
    # Catches: a first row left empty or at zero because no earlier day exists; Saturdays left out of the
    # count (the last trading day of July is a Saturday); days counted on the calendar (the 3rd trading day
    # of July is the 6th); the four days one day early or late; three days or five.
    days, by_hand = read_table(FIRST_MONTHS)
    assert_rows(weights_of(market(days)).iloc[:-1], by_hand)


@needs_code
def test_R3_R4_R5_three_months_around_the_turn_of_the_year_row_by_row():
    # Catches: a month end looked for on the last calendar day (31 December is a Saturday); the first three
    # calendar days instead of trading days (1 and 2 January are closed); the turn of the year treated
    # differently from other turns; a position in the middle of a month.
    days, by_hand = read_table(YEAR_END)
    assert_rows(weights_of(market(days)).iloc[:-1], by_hand)


@needs_code
def test_R2_R6_twelve_years_of_weekdays_with_holidays():
    # The project's made-up calendar: weekdays without 1 January, 30 May, 4 July and 25 December.
    # 30 May is the last weekday of May in 1997 and 2003, and the last but one in most other years, so a count
    # of weekdays goes wrong there. Twelve Januaries also catch a count that forgets the year.
    data = make_market(1, 1996, 2007)
    closed = pd.to_datetime(["1996-05-30", "1997-05-30", "1999-01-01"])
    assert not data.calendar.isin(closed).any(), "the made-up calendar no longer has the closed days this test rests on"
    weights = weights_of(data)
    assert_rows(weights.iloc[:-1], expected_weights(data.calendar))
    assert_days(
        weights,
        {
            "1997-05-28": 1.0,  # Wednesday; Thursday 29 is the last trading day of May, because Friday 30 is closed
            "1997-05-29": 1.0,  # the next row, Monday 2 June, is the 1st of June
            "1996-05-29": 1.0,  # Wednesday; Thursday 30 is closed, so the next row, Friday 31, is the last of May
            "1996-05-28": 0.0,  # the next row is the last but one
            "1998-12-31": 1.0,  # Thursday; the next row, Monday 4 January, is the 1st of January
            "1999-01-05": 1.0,  # the 2nd of January; the next row is the 3rd
            "1999-01-06": 0.0,  # the 3rd; the next row is the 4th
        },
    )


SATURDAY_YEARS = open_days(
    "1926-07-01",
    "1930-12-31",
    saturdays=True,
    closed=[f"{year}-{day}" for year in range(1926, 1931) for day in ("01-01", "07-04", "12-25")],
)


@needs_code
def test_R6_four_and_a_half_years_with_saturday_sessions():
    # Monday to Saturday, closed on 1 January, 4 July and 25 December. A count of weekdays, or of rows that
    # are not Saturdays, fails in every month that begins or ends near a Saturday.
    weights = weights_of(market(SATURDAY_YEARS))
    assert_rows(weights.iloc[:-1], expected_weights(SATURDAY_YEARS))
    assert_days(
        weights,
        {
            "1927-09-29": 1.0,  # Thursday; the next row, Friday 30, is the last of September
            "1927-09-30": 1.0,  # the next row, Saturday 1 October, is the 1st of October
            "1927-10-01": 1.0,  # Saturday, the 1st; the next row, Monday 3, is the 2nd
            "1927-10-03": 1.0,  # the 2nd; the next row, Tuesday 4, is the 3rd
            "1927-10-04": 0.0,  # the 3rd; the next row is the 4th
            "1926-10-28": 0.0,  # Thursday; the next row, Friday 29, is the last but one
            "1926-10-29": 1.0,  # the next row, Saturday 30, is the last of October
            "1926-10-30": 1.0,  # Saturday; the next row, Monday 1 November, is the 1st of November
        },
    )


UNUSUAL_CLOSINGS = [
    "2011-04-29",  # the last weekday of April
    "2011-08-01", "2011-08-02",  # the first two weekdays of August
    "2012-10-29", "2012-10-30",  # the two weekdays before the last one of October
    "2012-12-24", "2012-12-25", "2012-12-26", "2012-12-27", "2012-12-28", "2012-12-31", "2013-01-01", "2013-01-02",
    "2013-06-10", "2013-06-11", "2013-06-12", "2013-06-13", "2013-06-14",  # a week in the middle of June
]  # fmt: skip


@needs_code
def test_R6_closed_days_move_the_four_days_and_nothing_else_does():
    # The count is among the dates of the data, whatever the reason a day is missing and however long the gap.
    # The two closed days at the end of October 2012 stand for a closing that nobody knew of on the Friday
    # before. As R6 is written the Friday still gets weight 1: the dates of the data count as known in advance.
    # review.md says what that means (stage one, the finding on closings at short notice).
    days = open_days("2011-01-03", "2013-12-31", closed=UNUSUAL_CLOSINGS)
    weights = weights_of(market(days))
    assert_rows(weights.iloc[:-1], expected_weights(days))
    assert_days(
        weights,
        {
            "2011-04-26": 0.0,  # Tuesday; the next row is the last but one
            "2011-04-27": 1.0,  # the next row, Thursday 28, is the last of April: Friday 29 is closed
            "2011-04-28": 1.0,  # the next row, Monday 2 May, is the 1st of May
            "2011-07-29": 1.0,  # the last of July; the next row, Wednesday 3 August, is the 1st of August
            "2011-08-03": 1.0,  # the 1st; the next row is the 2nd
            "2011-08-04": 1.0,  # the 2nd; the next row, Friday 5, is the 3rd
            "2011-08-05": 0.0,  # the 3rd; the next row is the 4th
            "2012-10-25": 0.0,  # Thursday; the next row, Friday 26, is the last but one
            "2012-10-26": 1.0,  # the next row, Wednesday 31, is the last of October
            "2012-10-31": 1.0,  # the next row is the 1st of November
            "2012-12-19": 0.0,  # Wednesday; the next row is the last but one
            "2012-12-20": 1.0,  # the next row, Friday 21, is the last of December
            "2012-12-21": 1.0,  # the next row, Thursday 3 January, is the 1st of January
            "2013-01-03": 1.0,  # the 1st; the next row is the 2nd
            "2013-01-04": 1.0,  # the 2nd; the next row, Monday 7, is the 3rd
            "2013-01-07": 0.0,  # the 3rd; the next row is the 4th
            "2013-06-07": 0.0,  # the row before the closed week, in the middle of the month
        },
    )


@needs_code
def test_R4_R5_only_one_and_zero_and_four_days_held_in_every_month():
    # Without my computation: the weights are 1 or 0, never short, never a part, never empty, and the engine
    # holds the market on exactly four days of every whole month.
    data = make_market(2, 1950, 1959)
    weights = weights_of(data).iloc[:-1]
    assert set(weights.unique()) == {0.0, 1.0}
    held = run_weights(SPEC, weights_of(data), data.series("mkt")).held["mkt"]
    per_month = held.groupby([held.index.year, held.index.month]).sum()
    assert per_month.iloc[1:].tolist() == [4.0] * 119  # the first month lacks its first day, which nobody can hold
    assert per_month.iloc[0] == 3.0


# ---- no return enters the decision (R6) ----

OTHER_RETURNS = {
    "losses on every day": lambda n: -np.arange(1, n + 1) / 10_000,
    "no move at all": lambda n: np.zeros(n),
    "up by half on even rows and down by half on odd ones": lambda n: np.where(np.arange(n) % 2 == 0, 0.5, -0.5),
    "down by half on even rows and up by half on odd ones": lambda n: np.where(np.arange(n) % 2 == 0, -0.5, 0.5),
    "drawn at random": lambda n: np.random.default_rng(7).normal(0.0, 0.01, n),
}


@needs_code
@pytest.mark.parametrize("returns", OTHER_RETURNS)
def test_R6_the_weights_are_the_same_whatever_the_market_does(returns):
    # Catches a weight set from the return of its own day, of the day it is held on, or of any later day.
    days, by_hand = read_table(YEAR_END)
    assert_rows(weights_of(market(days, OTHER_RETURNS[returns](len(days)))).iloc[:-1], by_hand)


@needs_code
def test_R6_two_made_up_markets_on_one_calendar_get_the_same_weights():
    quiet, planted = make_market(1, 1996, 2007), make_market(5, 1996, 2007, effect="turn_of_month")
    assert not quiet.series("mkt").equals(planted.series("mkt"))
    assert weights_of(quiet).iloc[:-1].equals(weights_of(planted).iloc[:-1])


# Around the two turns of YEAR_END: the row before the last but one, the four rows with weight 1, and after.
CUTS = ["2005-11-28", "2005-11-29", "2005-11-30", "2005-12-01", "2005-12-02", "2005-12-05", "2005-12-15",
        "2005-12-28", "2005-12-29", "2005-12-30", "2006-01-03", "2006-01-04", "2006-01-05"]  # fmt: skip


@needs_code
@pytest.mark.parametrize("cut", CUTS)
def test_R6_a_weight_is_set_before_the_return_it_earns_is_known(cut):
    # On the cut date no later return is known, but the dates are. The weights up to the cut must be the ones
    # of the table: the weight of 29 December is 1 although the return of the 30th is not there yet.
    # Catches trading days counted among the returns that exist, and a look at tomorrow's return.
    days, by_hand = read_table(YEAR_END)
    weights = weights_of(cut_after(market(days), cut))
    known = days <= pd.Timestamp(cut)
    assert_rows(weights[known], [weight for weight, use in zip(by_hand, known) if use])


@needs_code
@pytest.mark.parametrize("cut", CUTS)
def test_R6_garbage_in_later_returns_changes_no_weight(cut):
    days, by_hand = read_table(YEAR_END)
    assert_rows(weights_of(poison_after(market(days), cut, "mkt")).iloc[:-1], by_hand)


@needs_code
def test_R6_earlier_and_later_years_change_no_weight():
    # The same five years alone and inside twelve. Only the last row of the short table may differ.
    long = make_market(3, 1996, 2007)
    table = pd.DataFrame({"mkt": long.series("mkt")})
    short = MarketData(table.loc["1999-01-01":"2003-12-31"], "daily")
    alone = weights_of(short).iloc[:-1]
    assert alone.equals(weights_of(long)[alone.index])


# ---- the returns of the strategy, worked out by hand ----
#
# YEAR_END with the ramp: row i of the 62 earns i / 10000. November is rows 1 to 21, December rows 22 to 42,
# January rows 43 to 62.
#
# A weight is held on the next row, so the market is held on the rows after those with weight 1:
#     rows 2, 3 (2 and 3 November), 21 (30 November), 22, 23, 24 (1, 2 and 5 December), 42 (30 December),
#     43, 44, 45 (3, 4 and 5 January) and 62 (31 January).
# Row 1 has no weight behind it, so the returns begin with row 2.
#
# The paper's own years end in 2005 (spec.yaml), which is rows 2 to 42: 41 days, 7 of them held.
# The average weight is 7/41, and the judged return of a day ("timing") is (held - 7/41) times the return.
#
# By month, in units of 1/10000. November is not whole (its first day is missing), so it is left out.
#     December: strategy 22 + 23 + 24 + 42 = 111; market 22 + ... + 42 = 21 * 32 = 672
#     January:  strategy 43 + 44 + 45 + 62 = 194; market 43 + ... + 62 = 20 * 52.5 = 1050
YEAR_END_HELD_ROWS = [2, 3, 21, 22, 23, 24, 42, 43, 44, 45, 62]
YEAR_END_MONTHLY = {
    "yyyymm": [200512, 200601],
    "strategy": [0.0111, 0.0194],
    "benchmark": [0.0672, 0.1050],
    "ret_ls": [0.0111 - 7 / 41 * 0.0672, 0.0194 - 7 / 41 * 0.1050],
}

# FIRST_MONTHS with the ramp: row i of the 51 earns i / 10000. July is rows 1 to 25, August rows 26 to 51.
#
# Held: rows 2, 3 (2 and 6 July), 25 (Saturday 31 July), 26, 27, 28 (2, 3 and 4 August) and 51 (31 August).
# The first return of the series, that of 1 July, cannot be held: no row stands before it.
# All 50 days with a return are in the own years, 7 of them held: the average weight is 7/50.
#
# July is not whole. August: strategy 26 + 27 + 28 + 51 = 132; market 26 + ... + 51 = 26 * 38.5 = 1001.
FIRST_MONTHS_HELD_ROWS = [2, 3, 25, 26, 27, 28, 51]
FIRST_MONTHS_MONTHLY = {
    "yyyymm": [192608],
    "strategy": [0.0132],
    "benchmark": [0.1001],
    "ret_ls": [0.0132 - 7 / 50 * 0.1001],
}

EXAMPLES = {
    "year end": (YEAR_END, YEAR_END_HELD_ROWS, 7 / 41, YEAR_END_MONTHLY),
    "first months": (FIRST_MONTHS, FIRST_MONTHS_HELD_ROWS, 7 / 50, FIRST_MONTHS_MONTHLY),
}


def assert_hand_worked_returns(run, days, held_rows, average_weight, monthly):
    rows = np.arange(2, len(days) + 1)
    held = np.isin(rows, held_rows).astype(float)
    assert run.held.index.equals(days[1:])
    assert run.held["mkt"].tolist() == held.tolist()
    assert run.w_bar == {"mkt": pytest.approx(average_weight)}
    assert run.periods["strategy"].tolist() == pytest.approx((held * rows / 10_000).tolist())
    assert run.periods["benchmark"].tolist() == pytest.approx((rows / 10_000).tolist())
    assert run.periods["judged"].tolist() == pytest.approx(((held - average_weight) * rows / 10_000).tolist())
    assert run.monthly["yyyymm"].tolist() == monthly["yyyymm"]
    for column in ("strategy", "benchmark", "ret_ls"):
        assert run.monthly[column].tolist() == pytest.approx(monthly[column])


@pytest.mark.parametrize("example", EXAMPLES)
def test_the_engine_turns_my_weights_into_the_returns_worked_out_by_hand(example):
    # No code of the case runs here: the weights are those of the table, and the last row is left empty.
    text, held_rows, average_weight, monthly = EXAMPLES[example]
    days, by_hand = read_table(text)
    weights = pd.Series([*by_hand, np.nan], index=days)
    run = run_weights(SPEC, weights, pd.Series(ramp(days), index=days))
    assert_hand_worked_returns(run, days, held_rows, average_weight, monthly)


@needs_code
@pytest.mark.parametrize("example", EXAMPLES)
def test_the_whole_case_gives_the_returns_worked_out_by_hand(example):
    # The same numbers from the case's own code and the fields of spec.yaml: the market is traded, the weights
    # are held as they are, the judged return is what comes from moving in and out, the own years end in 2005.
    text, held_rows, average_weight, monthly = EXAMPLES[example]
    days, _ = read_table(text)
    assert_hand_worked_returns(run_market_case(CASE, market(days)), days, held_rows, average_weight, monthly)


@needs_code
def test_the_saturday_at_the_end_of_july_1926_is_held_and_the_first_of_july_is_not():
    days, _ = read_table(FIRST_MONTHS)
    run = run_market_case(CASE, market(days))
    assert run.held.index[0] == pd.Timestamp("1926-07-02")
    assert run.held.loc["1926-07-31", "mkt"] == 1.0
    assert run.periods.loc["1926-07-31", "strategy"] == pytest.approx(25 / 10_000)
    assert run.held.loc["1926-07-30", "mkt"] == 0.0


# ---- stage two: tests added after the code was read ----
#
# Each of them was written for a wrong version of signal.py that every earlier test let through (review.md).

# A month with one, two or three trading days. No month of the real series is so short; the rules still say
# what to do. A day that is both one of the first three and the last of its month is held once, with weight 1.
# The closings here are made up. The table is read like the two above.
SHORT_MONTHS = """
2001-04-23 1  Mon  first row of the data, counted as the 1st of April; the next row is the 2nd
2001-04-24 1  Tue  2nd; the next row is the 3rd
2001-04-25 0  Wed  3rd; the next row is the 4th
2001-04-26 0  Thu  4th; the next row is the last but one
2001-04-27 1  Fri  last but one; the next row is the last of April
2001-04-30 1  Mon  last of April; the next row, 15 May, is the 1st of May and also its last
2001-05-15 1  Tue  the only day of May; the next row is the 1st of June
2001-06-04 1  Mon  1st of June; the next row is the 2nd and also the last
2001-06-05 1  Tue  last of June; the next row is the 1st of July
2001-07-02 1  Mon  1st of July; the next row is the 2nd
2001-07-03 1  Tue  2nd; the next row is the 3rd and also the last
2001-07-05 1  Thu  last of July; the next row is the 1st of August
2001-08-01 1  Wed  1st of August; the next row is the 2nd
2001-08-02 1  Thu  2nd; the next row is the 3rd
2001-08-03 1  Fri  3rd; the next row, the 4th, is the last of August
2001-08-06 1  Mon  last of August; the next row is the 1st of September
2001-09-03 1  Mon  1st of September; the next row is the 2nd
2001-09-04 1  Tue  2nd; the next row is the 3rd
2001-09-05 0  Wed  3rd; the next row is the 4th
2001-09-06 0  Thu  4th; the next row is the last but one
2001-09-07 1  Fri  last but one; the next row is the last of September
2001-09-10 -  Mon  last row of the data
"""


@needs_code
def test_R2_R4_months_with_very_few_trading_days_row_by_row():
    # Catches: the two conditions added up, which gives weight 2 on a day that meets both, or taken as "one but
    # not both"; short months left out; a last day that counts only late in the month; nothing held over a
    # closed stretch of two weeks or more.
    days, by_hand = read_table(SHORT_MONTHS)
    assert expected_weights(days) == by_hand
    assert_rows(weights_of(market(days)).iloc[:-1], by_hand)


# The shape of the whole real period, 1926 to 2025: it begins in July, has Saturday sessions until May 1952
# (from memory) and a stretch without trading in March 1933.
WHOLE_PERIOD = open_days("1926-07-01", "1952-05-31", saturdays=True, closed=pd.date_range("1933-03-04", "1933-03-14")).append(
    open_days("1952-06-02", "2025-12-31")
)
LONG_RETURNS = {
    "ramp": lambda n: np.arange(1, n + 1) / 10_000_000,
    "losses on every day": lambda n: np.full(n, -0.0004),
    "wild, and down by a quarter now and then": lambda n: np.where(
        np.arange(n) % 97 == 0, -0.25, np.random.default_rng(11).normal(0.0, 0.04, n)
    ),
}


@needs_code
@pytest.mark.parametrize("returns", LONG_RETURNS)
def test_R3_R6_the_whole_period_has_one_rule_in_every_year_whatever_the_returns(returns):
    # Catches: a rule that stops or changes in years no other test covers (1931-1949, 1960-1995, after 2013);
    # Saturdays dropped from the count in later years only; a weight from a long window of past returns, which
    # the short tables cannot fill.
    weights = weights_of(market(WHOLE_PERIOD, LONG_RETURNS[returns](len(WHOLE_PERIOD))))
    assert_rows(weights.iloc[:-1], expected_weights(WHOLE_PERIOD))
    assert_days(
        weights,
        {
            "1933-03-02": 1.0,  # the 2nd of March; the next row, Friday 3, is the 3rd
            "1933-03-03": 0.0,  # the 3rd; the next row, Wednesday 15, is the 4th
            "1941-05-29": 0.0,  # Thursday; the next row, Friday 30, is the last but one in this calendar
            "1941-05-30": 1.0,  # the next row, Saturday 31, is the last of May
            "1941-05-31": 1.0,  # Saturday; the next row, Monday 2 June, is the 1st of June
            "1975-06-27": 1.0,  # Friday; the next row, Monday 30, is the last of June
            "2025-12-30": 1.0,  # Tuesday; the next row is the last of December and of the data
        },
    )
