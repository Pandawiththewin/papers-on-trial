"""The breaker's tests for kamstra2003. Stage one: written from the rules and the paper, before any code existed.

The rules (spec.yaml): all the money is in one of two stock markets. It is in Sweden while the north has its fall
and winter, September 21 to March 20, and in Australia for the other half of the year (R2 and R3; the dates are the
paper's, p. 333, footnote 9). The returns here are monthly, so each of the two moves of a year is made at the month
end nearest to its date (R4). Nothing but the calendar sets a weight (R5). The strategy is judged by what it earns
beyond one half in each market (R6).

This file holds a second computation of the weights, `my_weights`, which counts days from the paper's two dates,
and tables typed by hand. The tests of the whole case run twice: on the breaker's weights with the engine alone,
which passes before any code exists and so checks the hand-worked numbers, and through the case's own code.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pot.market.data import MarketData, case_view
from pot.market.engine import run_weights
from pot.market.runner import case_weights, load_weights_function, run_market_case
from pot.market.spec import load_market_spec
from pot.synth.market import make_market

CASE = Path(__file__).parent
SPEC = load_market_spec(CASE / "spec.yaml")
SWEDEN, AUSTRALIA = "country_Sweden", "country_Austrlia"  # the public file shortens the second name so
MARKETS = {"S": SWEDEN, "A": AUSTRALIA}

# R4, by hand: the market that holds everything in the month AFTER a row, by the calendar month of the row.
# A row of September is followed by October, the first month in Sweden, and a row of February by March, the last.
# A row of March is followed by April, the first month in Australia, and a row of August by September, the last.
AFTER_A_ROW_OF = {1: "S", 2: "S", 3: "A", 4: "A", 5: "A", 6: "A", 7: "A", 8: "A", 9: "S", 10: "S", 11: "S", 12: "S"}
# The same seen from the month in which a return is earned: Sweden earns October to March, Australia April to September.
EARNED_IN = {1: "S", 2: "S", 3: "S", 4: "A", 5: "A", 6: "A", 7: "A", 8: "A", 9: "A", 10: "S", 11: "S", 12: "S"}

# Three years, row by row. S: the row's weights are Sweden 1 and Australia 0. A: Sweden 0 and Australia 1.
# 1984 is a leap year.
ROW_BY_ROW = """
    1982-09 S   1982-10 S   1982-11 S   1982-12 S   1983-01 S   1983-02 S
    1983-03 A   1983-04 A   1983-05 A   1983-06 A   1983-07 A   1983-08 A
    1983-09 S   1983-10 S   1983-11 S   1983-12 S   1984-01 S   1984-02 S
    1984-03 A   1984-04 A   1984-05 A   1984-06 A   1984-07 A   1984-08 A
    1984-09 S   1984-10 S   1984-11 S   1984-12 S   1985-01 S   1985-02 S
    1985-03 A   1985-04 A   1985-05 A   1985-06 A   1985-07 A   1985-08 A
"""

# Thirty months each, far from the paper's own years on both sides (R2: the same dates every year).
OTHER_TIMES = ["1926-07", "1974-11", "2027-01", "2040-06"]


# ---- made-up data ----


def month_ends(first: str, rows: int) -> pd.DatetimeIndex:
    """One date a month, the last day of each, as the public monthly files are dated. first: such as "1982-09"."""
    start = pd.Timestamp(first) + pd.offsets.MonthEnd(0)
    return pd.DatetimeIndex(pd.date_range(start, periods=rows, freq=pd.offsets.MonthEnd()), freq=None)


def made_up(calendar: pd.DatetimeIndex, seed: int = 1) -> MarketData:
    """Returns with nothing in them for both markets, on any monthly calendar."""
    rng = np.random.default_rng(seed)
    columns = {SWEDEN: rng.normal(0.01, 0.06, len(calendar)), AUSTRALIA: rng.normal(0.01, 0.05, len(calendar))}
    return MarketData(pd.DataFrame(columns, index=calendar), "monthly")


def long_market(seed: int = 1, first_year: int = 1975, last_year: int = 2026) -> MarketData:
    """The project's own made-up market, monthly. It dates a month on its last trading day."""
    return make_market(seed, first_year, last_year, "monthly", returns=(SWEDEN, AUSTRALIA))


def returns_of(data: MarketData) -> pd.DataFrame:
    return pd.DataFrame({name: data.series(name) for name in (SWEDEN, AUSTRALIA)})


def percent_table(first: str, sweden: list, australia: list) -> MarketData:
    """A small table typed in percent. The first number of each list belongs to the month `first`."""
    table = pd.DataFrame({SWEDEN: sweden, AUSTRALIA: australia}, index=month_ends(first, len(sweden)), dtype=float)
    return MarketData(table / 100.0, "monthly")


def frame(calendar: pd.DatetimeIndex, letters) -> pd.DataFrame:
    """The weights that a row of letters stands for."""
    letters = list(letters)
    assert len(letters) == len(calendar) and set(letters) <= set(MARKETS)
    columns = {SWEDEN: [float(x == "S") for x in letters], AUSTRALIA: [float(x == "A") for x in letters]}
    return pd.DataFrame(columns, index=calendar)


def by_the_month(calendar: pd.DatetimeIndex) -> pd.DataFrame:
    """The hand-typed table AFTER_A_ROW_OF on a calendar."""
    return frame(calendar, [AFTER_A_ROW_OF[month] for month in calendar.month])


# ---- the breaker's own computation of the weights, from the two dates of R2 ----

MONEY_MUST_BE_IN = {SWEDEN: (9, 21), AUSTRALIA: (3, 21)}  # from this month and day on, every year (R2, R3)


def nearest_month_end(first_day: pd.Timestamp) -> pd.Timestamp:
    """R4. The move falls between the close of the day before first_day and first_day itself. A month end is a close."""
    moved_at = first_day - pd.Timedelta(days=1)
    before = first_day.replace(day=1) - pd.Timedelta(days=1)  # the end of the month before
    after = first_day + pd.offsets.MonthEnd(0)  # the end of the month of the move
    days_back, days_on = (moved_at - before).days, (after - moved_at).days
    assert days_back != days_on
    return before if days_back < days_on else after


def my_weights(calendar: pd.DatetimeIndex) -> pd.DataFrame:
    """For every row, the market of the last move made no later than the end of the row's month.

    A move made at the end of a month is already in that month's row, because the row of a month decides what is
    held in the month after it.
    """
    moves = sorted(
        (nearest_month_end(pd.Timestamp(year, month, day)), market)
        for year in range(calendar[0].year - 1, calendar[-1].year + 1)
        for market, (month, day) in MONEY_MUST_BE_IN.items()
    )
    held = []
    for date in calendar:
        end_of_month = date + pd.offsets.MonthEnd(0)
        held.append([market for moved, market in moves if moved <= end_of_month][-1])
    columns = {name: [float(market == name) for market in held] for name in (SWEDEN, AUSTRALIA)}
    return pd.DataFrame(columns, index=calendar)


# ---- the case's own code ----


def the_code():
    """The case's compute_weights. While there is no signal.py, a test that needs it is not run."""
    if not (CASE / "signal.py").is_file():
        pytest.skip("no signal.py yet: this test was written before the code")
    return load_weights_function(CASE)


def case_weights_on(data: MarketData) -> pd.DataFrame:
    """What the case's code returns on the inputs its spec declares, after the engine's own checks of shape."""
    return case_weights(SPEC, the_code(), case_view(SPEC, data))[[SWEDEN, AUSTRALIA]]


def same(actual: pd.DataFrame, expected: pd.DataFrame, where: str = "") -> None:
    """Every weight is exactly the expected 0 or 1, on every date. An empty weight is a wrong one."""
    assert actual.index.equals(expected.index), f"{where}: other dates than expected"
    assert list(actual.columns) == list(expected.columns) == [SWEDEN, AUSTRALIA]
    wrong = ~(actual.to_numpy() == expected.to_numpy()).all(axis=1)
    if wrong.any():
        row = int(np.flatnonzero(wrong)[0])
        raise AssertionError(
            f"{where + ': ' if where else ''}{int(wrong.sum())} of {len(wrong)} rows are wrong. The first is the row "
            f"of {actual.index[row]:%B %Y}: Sweden {actual.iloc[row, 0]} and Australia {actual.iloc[row, 1]}, "
            f"expected Sweden {expected.iloc[row, 0]} and Australia {expected.iloc[row, 1]}"
        )


# ---- the weights, row by row ----


def test_R4_the_breakers_own_computation_agrees_with_the_tables_typed_by_hand():
    """Needs no code. The two dates of R2, moved to their nearest month ends, give the rows that R4 lists."""
    # 10 days from the close of September 20 to the end of September and 11 from the close of March 20 to the end of
    # March, against 20 days back to the end of August or of February, leap year or not.
    assert nearest_month_end(pd.Timestamp(1999, 9, 21)) == pd.Timestamp(1999, 9, 30)
    assert nearest_month_end(pd.Timestamp(1999, 3, 21)) == pd.Timestamp(1999, 3, 31)
    assert nearest_month_end(pd.Timestamp(2000, 3, 21)) == pd.Timestamp(2000, 3, 31)
    words = ROW_BY_ROW.split()
    calendar = month_ends(words[0], len(words) // 2)
    assert [f"{date:%Y-%m}" for date in calendar] == words[0::2]
    same(my_weights(calendar), frame(calendar, words[1::2]), "three years by hand")
    for seed in (1, 2):
        long = long_market(seed).calendar
        same(my_weights(long), by_the_month(long), "52 years by the table of months")
    for first in OTHER_TIMES:
        far = month_ends(first, 30)
        same(my_weights(far), by_the_month(far), f"30 months from {first} by the table of months")


def test_R4_three_years_row_by_row():
    words = ROW_BY_ROW.split()
    calendar = month_ends(words[0], len(words) // 2)
    same(case_weights_on(made_up(calendar)), frame(calendar, words[1::2]))


@pytest.mark.parametrize("seed", [1, 2])
def test_R4_fifty_two_years_of_the_projects_made_up_market(seed):
    """January 1975 to December 2026: before, inside and after the paper's own years the rule is the same."""
    data = long_market(seed)
    weights = case_weights_on(data)
    same(weights, my_weights(data.calendar), "against the breaker's computation")
    same(weights, by_the_month(data.calendar), "against the table of months")


@pytest.mark.parametrize("first", OTHER_TIMES)
def test_R2_the_seasons_are_the_same_in_every_year(first):
    """Long before the paper's own years and long after them, the month of a row sets its weights as it does inside."""
    calendar = month_ends(first, 30)
    weights = case_weights_on(made_up(calendar))
    same(weights, my_weights(calendar), "against the breaker's computation")
    same(weights, by_the_month(calendar), "against the table of months")


@pytest.mark.parametrize("month", range(1, 13))
def test_R4_R5_the_first_row_is_set_by_its_own_month(month):
    """No start-up window and no market by default: whatever month the data begin in, the first row is right."""
    calendar = month_ends(f"1990-{month:02d}", 14)
    weights = case_weights_on(made_up(calendar, seed=month))
    expected = MARKETS[AFTER_A_ROW_OF[month]]
    assert weights.iloc[0].to_dict() == {SWEDEN: float(expected == SWEDEN), AUSTRALIA: float(expected == AUSTRALIA)}
    same(weights, my_weights(calendar))


@pytest.mark.parametrize("month", range(1, 13))
def test_R4_the_last_row_has_both_weights(month):
    """The last row has no month after it in the data, but its own month says what would be held next."""
    calendar = month_ends("1990-01", 12 + month)
    assert calendar[-1].month == month
    weights = case_weights_on(made_up(calendar, seed=month))
    expected = MARKETS[AFTER_A_ROW_OF[month]]
    assert weights.iloc[-1].to_dict() == {SWEDEN: float(expected == SWEDEN), AUSTRALIA: float(expected == AUSTRALIA)}
    same(weights, my_weights(calendar))


def test_R3_all_the_money_is_in_exactly_one_market():
    weights = case_weights_on(long_market())
    assert weights.notna().all().all()
    assert set(np.unique(weights.to_numpy())) == {0.0, 1.0}
    assert (weights[SWEDEN] + weights[AUSTRALIA] == 1.0).all()
    # Six rows of every year for each market.
    assert (weights.groupby(weights.index.year).sum() == 6.0).all().all()


def test_R5_no_return_changes_a_weight():
    data = long_market(1, 1980, 1995)
    table, expected = returns_of(data), my_weights(data.calendar)
    holes = table.copy()
    holes.iloc[1::2] = np.nan
    tables = {
        "as made up": table,
        "another made-up market": returns_of(long_market(2, 1980, 1995)),
        "turned upside down and blown up": -10.0 * table - 0.5,
        "the returns of the two markets exchanged": table.rename(columns={SWEDEN: AUSTRALIA, AUSTRALIA: SWEDEN}),
        "every return zero": table * 0.0,
        "no return at all": table * np.nan,
        "no Swedish return": table.assign(**{SWEDEN: np.nan}),
        "no Australian return": table.assign(**{AUSTRALIA: np.nan}),
        "every other month missing": holes,
    }
    for name, other in tables.items():
        same(case_weights_on(MarketData(other[[SWEDEN, AUSTRALIA]], "monthly")), expected, name)


@pytest.mark.parametrize("day", ["first", "15th", "20th", "21st", "last weekday", "last"])
def test_R4_the_month_of_a_row_decides_not_its_day(day):
    """A monthly calendar has one date in every month, on any day. A row of September is a row of September."""
    firsts = pd.date_range("1990-01-01", periods=40, freq=pd.offsets.MonthBegin())
    dates = {
        "first": firsts,
        "15th": firsts + pd.Timedelta(days=14),
        "20th": firsts + pd.Timedelta(days=19),
        "21st": firsts + pd.Timedelta(days=20),
        "last weekday": firsts + pd.offsets.BMonthEnd(0),
        "last": firsts + pd.offsets.MonthEnd(0),
    }[day]
    calendar = pd.DatetimeIndex(dates, freq=None)
    assert list(calendar.month) == list(firsts.month)
    same(case_weights_on(made_up(calendar)), by_the_month(calendar))


def test_R5_weights_do_not_depend_on_where_the_data_begin_or_end():
    calendar = month_ends("1981-01", 60)
    whole = case_weights_on(made_up(calendar))
    same(whole, my_weights(calendar))
    for cut in range(1, 14):
        same(case_weights_on(made_up(calendar[cut:], seed=cut)), whole.iloc[cut:], f"without the first {cut} months")
        same(case_weights_on(made_up(calendar[:-cut], seed=cut)), whole.iloc[:-cut], f"without the last {cut} months")


# ---- the whole case, worked by hand ----

THROUGH = ["the engine alone, on the breaker's weights", "the case's own code"]
IDS = ["engine_alone", "whole_case"]


def run(through: str, data: MarketData):
    """The case's fields applied to the breaker's weights by the engine, or the case as it will be run."""
    if through == THROUGH[0]:
        return run_weights(SPEC, my_weights(data.calendar), returns_of(data))
    the_code()
    return run_market_case(CASE, data)


def in_percent(values) -> list:
    return (100.0 * pd.Series(values)).tolist()


@pytest.mark.parametrize("through", THROUGH, ids=IDS)
def test_R3_R4_R6_the_year_2000_worked_by_hand(through):
    # Returns in percent. December 1999 has no row before it, so nobody earns its 9 and -9 (R5).
    #                                 Dec | Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec
    data = percent_table("1999-12", [9, 4, 1, -2, 3, 0, 5, -1, 2, -6, 7, 2, 3],
                                    [-9, 1, 3, 2, -1, 4, 0, 2, -3, 1, -8, 5, 1])  # fmt: skip
    found = run(through, data)
    assert found.held.index.equals(month_ends("2000-01", 12))
    # Sweden is held in January to March and in October to December, Australia in April to September.
    assert found.held[SWEDEN].tolist() == [1, 1, 1, 0, 0, 0, 0, 0, 0, 1, 1, 1]
    assert found.held[AUSTRALIA].tolist() == [0, 0, 0, 1, 1, 1, 1, 1, 1, 0, 0, 0]
    # The strategy earns the return of the market it holds:
    # 4 + 1 - 2 = 3 in Sweden, -1 + 4 + 0 + 2 - 3 + 1 = 3 in Australia, 7 + 2 + 3 = 12 in Sweden again. In all 18.
    strategy = [4, 1, -2, -1, 4, 0, 2, -3, 1, 7, 2, 3]
    # One half in each market: (4 + 1) / 2 = 2.5 in January, (1 + 3) / 2 = 2 in February, and so on. In all 12.5.
    neutral = [2.5, 2, 0, 1, 2, 2.5, 0.5, -0.5, -2.5, -0.5, 3.5, 2]
    # Each market is held in 6 of the 12 months, so the average weights are one half each, and what is judged is the
    # strategy less the neutral mix: 4 - 2.5 = 1.5 in January, 1 - 2 = -1 in February, and so on. In all 5.5.
    judged = [1.5, -1, -2, -2, 2, -2.5, 1.5, -2.5, 3.5, 7.5, -1.5, 1]
    assert found.w_bar == {SWEDEN: 0.5, AUSTRALIA: 0.5}
    assert in_percent(found.periods["strategy"]) == pytest.approx(strategy, abs=1e-9)
    assert in_percent(found.periods["benchmark"]) == pytest.approx(neutral, abs=1e-9)
    assert in_percent(found.periods["judged"]) == pytest.approx(judged, abs=1e-9)
    assert 100.0 * found.periods["judged"].sum() == pytest.approx(18 - 12.5, abs=1e-9)
    # A monthly case has one date a month, so the table by calendar month says the same.
    assert found.monthly["yyyymm"].tolist() == list(range(200001, 200013))
    assert in_percent(found.monthly["ret_ls"]) == pytest.approx(judged, abs=1e-9)
    assert in_percent(found.monthly["strategy"]) == pytest.approx(strategy, abs=1e-9)
    assert in_percent(found.monthly["benchmark"]) == pytest.approx(neutral, abs=1e-9)


@pytest.mark.parametrize("through", THROUGH, ids=IDS)
def test_R6_the_average_weights_are_those_of_the_papers_own_years_at_their_end(through):
    """The paper's own years end with 2000 (sample.end_year). Data from July 2000 to March 2001."""
    # Returns in percent. Nobody earns those of July 2000.
    #                                 Jul | Aug Sep Oct Nov Dec | Jan Feb Mar
    data = percent_table("2000-07", [9, 2, -5, 5, 0, 5, 10, -5, 0],
                                    [-9, 7, 5, -5, 5, 0, 5, 5, 10])  # fmt: skip
    found = run(through, data)
    assert found.held.index.equals(month_ends("2000-08", 8))
    assert found.held[SWEDEN].tolist() == [0, 0, 1, 1, 1, 1, 1, 1]
    assert found.held[AUSTRALIA].tolist() == [1, 1, 0, 0, 0, 0, 0, 0]
    # Of the five months of 2000, Sweden is held in three (October to December) and Australia in two (August and
    # September). These average weights are taken off in 2001 as well.
    assert found.w_bar == pytest.approx({SWEDEN: 0.6, AUSTRALIA: 0.4}, abs=1e-12)
    # In a month in Australia what is judged is (0 - 0.6) * Sweden + (1 - 0.4) * Australia = 0.6 * (Australia - Sweden):
    # August 0.6 * (7 - 2) = 3 and September 0.6 * (5 + 5) = 6.
    # In a month in Sweden it is (1 - 0.6) * Sweden + (0 - 0.4) * Australia = 0.4 * (Sweden - Australia):
    # October 0.4 * 10 = 4, November 0.4 * -5 = -2, December 0.4 * 5 = 2, January 0.4 * 5 = 2, February 0.4 * -10 = -4,
    # March 0.4 * -10 = -4. In all 7.
    assert in_percent(found.periods["judged"]) == pytest.approx([3, 6, 4, -2, 2, 2, -4, -4], abs=1e-9)
    assert in_percent(found.periods["strategy"]) == pytest.approx([7, 5, 5, 0, 5, 10, -5, 0], abs=1e-9)
    assert in_percent(found.periods["benchmark"]) == pytest.approx([4.5, 0, 0, 2.5, 2.5, 7.5, 0, 5], abs=1e-9)


@pytest.mark.parametrize("through", THROUGH, ids=IDS)
def test_R6_the_average_weights_are_those_of_the_papers_own_years_at_their_start(through):
    """The paper's own years begin with 1983 (sample.start_year). Data from October 1982 to May 1983."""
    # Returns in percent. Nobody earns those of October 1982. Its row, the first, already puts everything in Sweden.
    #                                 Oct | Nov Dec | Jan Feb Mar Apr May
    data = percent_table("1982-10", [9, 5, -5, 10, 0, 5, -5, 5],
                                    [-9, 0, 5, 5, 5, -5, 5, 10])  # fmt: skip
    found = run(through, data)
    assert found.held.index.equals(month_ends("1982-11", 7))
    assert found.held[SWEDEN].tolist() == [1, 1, 1, 1, 1, 0, 0]
    assert found.held[AUSTRALIA].tolist() == [0, 0, 0, 0, 0, 1, 1]
    # Of the five months of 1983, Sweden is held in three (January to March) and Australia in two (April and May).
    assert found.w_bar == pytest.approx({SWEDEN: 0.6, AUSTRALIA: 0.4}, abs=1e-12)
    # In Sweden 0.4 * (Sweden - Australia): November 0.4 * 5 = 2, December 0.4 * -10 = -4, January 0.4 * 5 = 2,
    # February 0.4 * -5 = -2, March 0.4 * 10 = 4. In Australia 0.6 * (Australia - Sweden): April 0.6 * 10 = 6 and
    # May 0.6 * 5 = 3. In all 11.
    assert in_percent(found.periods["judged"]) == pytest.approx([2, -4, 2, -2, 4, 6, 3], abs=1e-9)
    assert in_percent(found.periods["strategy"]) == pytest.approx([5, -5, 10, 0, 5, 5, 10], abs=1e-9)
    assert in_percent(found.periods["benchmark"]) == pytest.approx([2.5, 0, 7.5, 2.5, 0, 0, 7.5], abs=1e-9)


@pytest.mark.parametrize("through", THROUGH, ids=IDS)
def test_R6_what_is_judged_is_the_strategy_less_one_half_of_each_market(through):
    """On 38 years of the project's made-up market, 1975 to 2012."""
    data = long_market(3, 1975, 2012)
    found = run(through, data)
    dates = found.held.index
    assert dates.equals(data.calendar[1:])  # a position from the second month of the data on (R5)
    sweden, australia = data.series(SWEDEN)[dates], data.series(AUSTRALIA)[dates]
    in_sweden = np.array([EARNED_IN[month] == "S" for month in dates.month])
    assert (found.held[SWEDEN].to_numpy() == in_sweden).all()
    assert (found.held[AUSTRALIA].to_numpy() == ~in_sweden).all()
    # 1983 to 2000 are 216 months, 108 in each market.
    assert found.w_bar == {SWEDEN: 0.5, AUSTRALIA: 0.5}
    strategy, neutral = np.where(in_sweden, sweden, australia), 0.5 * sweden + 0.5 * australia
    np.testing.assert_allclose(found.periods["strategy"], strategy, rtol=0, atol=1e-12)
    np.testing.assert_allclose(found.periods["benchmark"], neutral, rtol=0, atol=1e-12)
    np.testing.assert_allclose(found.periods["judged"], strategy - neutral, rtol=0, atol=1e-12)
    np.testing.assert_allclose(found.monthly["ret_ls"], strategy - neutral, rtol=0, atol=1e-12)
    # Two moves a year (p. 338). The new market is first held in April and in October.
    moved = found.held[SWEDEN].diff().abs().to_numpy() > 0
    assert sorted(set(dates.month[moved])) == [4, 10]
    assert int(moved.sum()) == 2 * 38


# ---- stage two: written with the code in sight, for wrong versions that no test above and no test of the coder stopped ----


def test_stage_two_R5_no_return_changes_a_weight_in_any_year():
    """The test of R5 above looks at 1980 to 1995 only. A rule that leaves the market after a crash, or where a return
    is missing, but only in later or earlier years, passed it. Here are all the years from 1975 to 2026."""
    data = long_market(4)
    table, expected = returns_of(data), my_weights(data.calendar)
    tables = {
        "as made up": table,
        "turned upside down and blown up": -10.0 * table - 0.5,
        "blown up": 10.0 * table + 0.5,
        "every return zero": table * 0.0,
        "no return at all": table * np.nan,
        "no Swedish return": table.assign(**{SWEDEN: np.nan}),
        "no Australian return": table.assign(**{AUSTRALIA: np.nan}),
    }
    for name, other in tables.items():
        same(case_weights_on(MarketData(other, "monthly")), expected, name)


@pytest.mark.parametrize("rows", range(1, 8))
def test_stage_two_R4_R5_a_table_of_a_few_rows_is_enough(rows):
    """A row's own month sets its weights, so a table of one row has them too. The shortest table above has 8 rows."""
    for month in range(1, 13):
        calendar = month_ends(f"1990-{month:02d}", rows)
        same(case_weights_on(made_up(calendar, seed=month)), by_the_month(calendar), f"{rows} rows from month {month}")


def test_stage_two_the_year_of_publication():
    """Needs no code. The journal's issue is of March 2003 (the heads of pp. 324 to 343), so the years after
    publication begin with 2004. No test of the weights or of the returns sees this field."""
    assert SPEC.publication_year == 2003
