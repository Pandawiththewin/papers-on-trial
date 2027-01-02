"""The breaker's tests for asness2012, written in stage one, before any code for the case existed.

The rules in one sentence (R3 to R8 of spec.yaml): at the end of month t each asset's volatility is the
standard deviation of its 36 returns over the bill rate of months t-36 to t-1, the two weights are one over
volatility divided by their sum, and the engine holds them in month t+1.

A test that needs the coder's code is skipped while there is no signal.py. Once the code is there, every test
must run: 31 passed, none skipped.

THE HAND-MADE TABLE: 80 months from July 1926, the month in which the project's series begin.

    stocks   +2% in July 1926 and in every second month after it, -2% in the months between;
             October 1929, a -2% month, has -20% instead
    bonds    +1%, +1%, -1%, -1%, and so on from July 1926
    bills    0.1% to 0.5% a month; no weight may depend on them

Any 36 months in a row hold 18 months of each sign. Without October 1929 in the window the average is 0:

    stocks   squared deviations 36 x 0.0004, volatility 0.02 x root(36/35)
    bonds    squared deviations 36 x 0.0001, volatility 0.01 x root(36/35)
    weights  1/0.02 to 1/0.01 is 1 to 2: 1/3 in stocks, 2/3 in bonds

With October 1929 in the window:

    stocks   sum 18 x 0.02 - 17 x 0.02 - 0.20 = -0.18, average -0.005,
             squared deviations 35 x 0.0004 + 0.04 - 36 x 0.005 x 0.005 = 0.0531
    bonds    squared deviations 0.0036, as before
    ratio    root(0.0531 / 0.0036) = root(14.75) = 3.8405729
    weights  1 / (1 + 3.8405729) = 0.2065871 in stocks, 0.7934129 in bonds

    weights dated          their 36 months                stocks      bonds
    Jul 1926 - Jun 1929    fewer than 36 exist            none        none
    Jul 1929 - Oct 1929    end in Jun to Sep 1929         1/3         2/3
    Nov 1929 - Oct 1932    hold October 1929              0.2065871   0.7934129
    Nov 1932 - Feb 1933    begin in Nov 1929 or later     1/3         2/3

The weights dated October 1929 do not use October's own return. Those dated October 1932 are the last to use
it: their window is October 1929 to September 1932.

    month      held, stocks and bonds    stocks   bonds    strategy                   60/40 mix
    Aug 1929   1/3, 2/3                  -0.02    +0.01     0                         -0.008
    Sep 1929   1/3, 2/3                  +0.02    -0.01     0                         +0.008
    Oct 1929   1/3, 2/3                  -0.20    -0.01    -0.22/3 = -0.0733333       -0.124
    Nov 1929   1/3, 2/3                  +0.02    +0.01    +0.04/3 = +0.0133333       +0.016
    Dec 1929   0.2065871, 0.7934129      -0.02    +0.01    +0.0038024                 -0.008
    Jan 1930   the same                  +0.02    -0.01    -0.0038024                 +0.008
    Feb 1930   the same                  -0.02    -0.01    -0.0120659                 -0.016
    Mar 1930   the same                  +0.02    +0.01    +0.0120659                 +0.016
    ... these four months repeat, nine times in all, until November 1932 ...
    Dec 1932   1/3, 2/3                  -0.02    +0.01     0                         -0.008
    Jan 1933   1/3, 2/3                  +0.02    -0.01     0                         +0.008
    Feb 1933   1/3, 2/3                  -0.02    -0.01    -0.04/3 = -0.0133333       -0.016

That is 43 months with a position, all inside 1929 to 2009. Over them:

    the strategy sums to -0.22/3 and the mix to -0.124
    sum of mix squared        0.021904,     less 0.124 x 0.124 / 43    = 0.0215464186
    sum of mix x strategy     0.0124474273, less 0.124 x (0.22/3) / 43 = 0.0122359544
    slope of the strategy on the mix   0.0122359544 / 0.0215464186 = 0.5678880842
    alpha a month   (-0.22/3 + 0.5678880842 x 0.124) / 43 = -0.0000677956
    average weight in stocks   (7 x 1/3 + 36 x 0.2065871) / 43 = 0.2272202
"""

import functools
import math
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
ASSETS = ["mkt", "bond"]
WINDOW = 36  # R5: the returns of months t-36 to t-1
NEAR = 1e-9  # two weights or two returns closer than this are the same number

HAND_MONTHS = 80
CRASH = 39  # October 1929, with July 1926 as month 0
ROOT = math.sqrt(14.75)
THIRD = (1 / 3, 2 / 3)
AFTER_CRASH = (1 / (1 + ROOT), ROOT / (1 + ROOT))  # 0.2065871181 and 0.7934128819
HAND_WEIGHTS = [None] * 36 + [THIRD] * 4 + [AFTER_CRASH] * 36 + [THIRD] * 4
X = 0.01 - 0.03 * AFTER_CRASH[0]  # 0.0038023865: what the later weights earn with stocks at -2% and bonds at +1%
Y = 0.01 + 0.01 * AFTER_CRASH[0]  # 0.0120658712: the same with stocks at +2% and bonds at +1%
HAND_STRATEGY = [0.0, 0.0, -0.22 / 3, 0.04 / 3] + [X, -X, -Y, Y] * 9 + [0.0, 0.0, -0.04 / 3]
HAND_MIX = [-0.008, 0.008, -0.124, 0.016] + [-0.008, 0.008, -0.016, 0.016] * 9 + [-0.008, 0.008, -0.016]


# My own computation of the rules. It uses no window function and no table, so it shares nothing with the code.


def spread(values) -> float:
    """Standard deviation around the values' own average, divisor n-1 (R5, A2)."""
    average = math.fsum(values) / len(values)
    return math.sqrt(math.fsum((value - average) ** 2 for value in values) / (len(values) - 1))


def weights_by_the_rules(stocks, bonds) -> list:
    """R4 to R7: one pair (stocks, bonds) for each month t, or None where the rules form no portfolio."""
    pairs = []
    for t in range(len(stocks)):
        window = slice(t - WINDOW, t)  # the 36 months t-36 to t-1; month t itself is left out
        if t < WINDOW or any(math.isnan(value) for value in [*stocks[window], *bonds[window]]):
            pairs.append(None)
            continue
        raw_stocks, raw_bonds = 1.0 / spread(stocks[window]), 1.0 / spread(bonds[window])
        pairs.append((raw_stocks / (raw_stocks + raw_bonds), raw_bonds / (raw_stocks + raw_bonds)))
    return pairs


def run_by_the_rules(data: MarketData) -> dict:
    """R4 to R10 for a table without holes: what the whole case must give, worked out without the engine.

    The weights of month t are held in month t+1 (R4). The comparison portfolio is 60% stocks and 40% bonds
    in every month (R9). The slope of the strategy on it comes from the months of 1929 to 2009 in which a
    position is held (R2, R10), and alpha is the strategy less the slope times the mix, in every month.
    """
    stocks, bonds = data.series("mkt").tolist(), data.series("bond").tolist()
    pairs = weights_by_the_rules(stocks, bonds)
    first = next(t for t, pair in enumerate(pairs) if pair is not None) + 1
    rows = range(first, len(stocks))
    held = [pairs[row - 1] for row in rows]
    strategy = [pairs[row - 1][0] * stocks[row] + pairs[row - 1][1] * bonds[row] for row in rows]
    mix = [0.6 * stocks[row] + 0.4 * bonds[row] for row in rows]
    own = [1929 <= data.calendar[row].year <= 2009 for row in rows]
    own_mix = [value for value, inside in zip(mix, own) if inside]
    own_strategy = [value for value, inside in zip(strategy, own) if inside]
    average = math.fsum(own_mix) / len(own_mix)
    together = math.fsum((m - average) * s for m, s in zip(own_mix, own_strategy))
    slope = together / math.fsum((m - average) ** 2 for m in own_mix)
    return {
        "months": data.calendar[first:],
        "held": held,
        "strategy": strategy,
        "mix": mix,
        "slope": slope,
        "alpha": [s - slope * m for s, m in zip(strategy, mix)],
        "average_weights": [math.fsum(pair[i] for pair, inside in zip(held, own) if inside) / sum(own) for i in (0, 1)],
    }


# Made-up data, built with the engine's own MarketData and the project's seeded made-up market.


def monthly(stocks, bonds, bills=None, first="1926-07-31") -> MarketData:
    """Made-up monthly series as the engine takes them: mkt and bond over the bill rate, and the bill rate rf."""
    months = pd.date_range(first, periods=len(stocks), freq="ME")
    bills = [0.001 * (1 + t % 5) for t in range(len(stocks))] if bills is None else bills
    return MarketData(pd.DataFrame({"mkt": stocks, "bond": bonds, "rf": bills}, index=months, dtype=float), "monthly")


def hand_series() -> tuple[list, list]:
    stocks = [0.02 if t % 2 == 0 else -0.02 for t in range(HAND_MONTHS)]
    stocks[CRASH] = -0.20
    bonds = [0.01 if t % 4 < 2 else -0.01 for t in range(HAND_MONTHS)]
    return stocks, bonds


def hand_data() -> MarketData:
    return monthly(*hand_series())


@functools.cache
def made_up_market(first_year: int, last_year: int) -> MarketData:
    """A seeded made-up market: stocks, bonds a quarter as volatile, and a bill rate that moves a great deal."""
    market = make_market(1926, first_year, last_year, frequency="monthly", returns=("bond",))
    bills = 0.001 * (1 + (7 * np.arange(len(market.calendar))) % 11)  # 0.1% to 1.1% a month, in no simple order
    table = {"mkt": market.series("mkt"), "bond": 0.25 * market.series("bond"), "rf": bills}
    return MarketData(pd.DataFrame(table, index=market.calendar), "monthly")


def table_of(data: MarketData) -> pd.DataFrame:
    return pd.DataFrame({name: data.series(name) for name in data.series_names}, index=data.calendar)


def changed(data: MarketData, **columns) -> MarketData:
    """The same table with some columns replaced."""
    return MarketData(table_of(data).assign(**columns), "monthly")


def with_one_return(data: MarketData, name: str, row: int, value: float) -> MarketData:
    series = data.series(name)
    series.iloc[row] = value
    return changed(data, **{name: series})


def rules_on(data: MarketData) -> list:
    return weights_by_the_rules(data.series("mkt").tolist(), data.series("bond").tolist())


# The coder's code, and the comparisons.


def the_code_must_be_there() -> None:
    if not (CASE / "signal.py").is_file():
        pytest.skip("no signal.py yet: this test waits for the coder's code")


def coder_weights(data: MarketData) -> pd.DataFrame:
    """The coder's weights as the engine takes them: one row per month, the columns mkt and bond."""
    the_code_must_be_there()
    return case_weights(SPEC, load_weights_function(CASE), case_view(SPEC, data))


def whole_case(data: MarketData):
    the_code_must_be_there()
    return run_market_case(CASE, data)


def table_of_weights(pairs, calendar) -> pd.DataFrame:
    rows = [(math.nan, math.nan) if pair is None else pair for pair in pairs]
    return pd.DataFrame(rows, index=calendar, columns=ASSETS, dtype=float)


def months_that_differ(one: pd.DataFrame, other: pd.DataFrame) -> list[int]:
    """The rows in which two tables of weights are not the same. An empty weight against a number is a difference."""
    a, b = one[ASSETS].to_numpy(dtype=float), other[ASSETS].to_numpy(dtype=float)
    assert a.shape == b.shape
    differs = (np.isnan(a) != np.isnan(b)) | (np.abs(np.nan_to_num(a) - np.nan_to_num(b)) > NEAR)
    return np.flatnonzero(differs.any(axis=1)).tolist()


def assert_weights(got: pd.DataFrame, pairs) -> None:
    """The code's weights against mine, month by month: the same months without a portfolio, the same numbers."""
    want = table_of_weights(pairs, got.index)
    rows = months_that_differ(got, want)
    if rows:
        first = rows[0]
        pytest.fail(
            f"{len(rows)} of {len(got)} months differ. The first is {got.index[first]:%Y-%m}: "
            f"the code gives {got[ASSETS].iloc[first].tolist()}, the rules give {want.iloc[first].tolist()}"
        )


def assert_run(run, expected: dict) -> None:
    """A run of the engine against my own numbers, month by month."""
    assert run.held.index.equals(expected["months"]) and run.periods.index.equals(expected["months"])
    np.testing.assert_allclose(run.held[ASSETS].to_numpy(), np.array(expected["held"]), rtol=0, atol=NEAR)
    np.testing.assert_allclose(run.periods["strategy"], expected["strategy"], rtol=0, atol=NEAR)
    np.testing.assert_allclose(run.periods["benchmark"], expected["mix"], rtol=0, atol=NEAR)
    assert run.beta == pytest.approx(expected["slope"], abs=NEAR)
    np.testing.assert_allclose(run.periods["judged"], expected["alpha"], rtol=0, atol=NEAR)
    assert [run.w_bar[name] for name in ASSETS] == pytest.approx(expected["average_weights"], abs=NEAR)
    assert run.monthly["yyyymm"].tolist() == [month.year * 100 + month.month for month in expected["months"]]
    np.testing.assert_allclose(run.monthly["ret_ls"], expected["alpha"], rtol=0, atol=NEAR)


def assert_hand_run(run) -> None:
    """The numbers of the table at the top of this file, as written there."""
    assert [f"{month:%Y-%m}" for month in run.held.index[[0, -1]]] == ["1929-08", "1933-02"] and len(run.held) == 43
    assert run.monthly["yyyymm"].iloc[0] == 192908
    held = np.array([THIRD] * 4 + [AFTER_CRASH] * 36 + [THIRD] * 3)
    np.testing.assert_allclose(run.held[ASSETS].to_numpy(), held, rtol=0, atol=NEAR)
    np.testing.assert_allclose(run.periods["strategy"], HAND_STRATEGY, rtol=0, atol=NEAR)
    np.testing.assert_allclose(run.periods["benchmark"], HAND_MIX, rtol=0, atol=NEAR)
    assert run.beta == pytest.approx(0.5678880842, abs=NEAR)
    assert run.periods["judged"].mean() == pytest.approx(-0.0000677956, abs=NEAR)
    assert run.w_bar == {"mkt": pytest.approx(0.2272202229, abs=NEAR), "bond": pytest.approx(0.7727797771, abs=NEAR)}


# Before any code exists: my own numbers against the arithmetic by hand, and against the engine.


def test_my_own_computation_gives_the_weights_worked_out_by_hand():
    assert AFTER_CRASH == pytest.approx((0.2065871181, 0.7934128819), abs=1e-10)
    calendar = hand_data().calendar
    mine = table_of_weights(weights_by_the_rules(*hand_series()), calendar)
    assert months_that_differ(mine, table_of_weights(HAND_WEIGHTS, calendar)) == []
    # A plainer table: stocks swing by 4% and bonds by 1%, so the volatilities are 4 to 1 and the weights 1/5 and 4/5.
    plain = weights_by_the_rules([0.04, -0.04] * 30, [0.01, -0.01] * 30)
    assert plain[:36] == [None] * 36 and all(pair == pytest.approx((0.2, 0.8)) for pair in plain[36:])


def test_the_engine_alone_turns_the_hand_worked_weights_into_the_hand_worked_returns():
    data = hand_data()
    run = run_weights(SPEC, table_of_weights(HAND_WEIGHTS, data.calendar), table_of(data)[ASSETS])
    assert_hand_run(run)
    assert_run(run, run_by_the_rules(data))


# The coder's weights.


def test_R5_R6_R7_the_hand_worked_weights_month_by_month():
    # The weights dated October 1929 must still be 1/3 and 2/3 (the month just ended is left out), those dated
    # November 1929 to October 1932 must be 0.2065871 and 0.7934129, and November 1932 must be back at 1/3 and 2/3.
    assert_weights(coder_weights(hand_data()), HAND_WEIGHTS)


def test_R6_the_calmer_asset_gets_the_larger_weight_one_to_four():
    data = monthly([0.04, -0.04] * 30, [0.01, -0.01] * 30)
    assert_weights(coder_weights(data), [None] * 36 + [(0.2, 0.8)] * 24)


def test_R5_no_portfolio_in_the_first_36_months_and_the_first_position_in_august_1929():
    # The series begin in July 1926. Their first 36 returns end in June 1929, July 1929 is left out of its own
    # window, so the first weights are dated July 1929 and the first month with a position is August 1929.
    data = hand_data()
    weights = coder_weights(data)
    assert weights.iloc[:36].isna().all().all()  # empty, not zero: a zero is a position in Treasury bills
    assert weights.iloc[36:].notna().all().all()
    assert f"{weights.index[36]:%Y-%m}" == "1929-07"
    run = whole_case(data)
    assert f"{run.held.index[0]:%Y-%m}" == "1929-08" and run.monthly["yyyymm"].iloc[0] == 192908


def test_R6_R7_both_weights_are_positive_and_add_up_to_one():
    formed = coder_weights(made_up_market(1950, 1969)).iloc[WINDOW:]
    assert formed.notna().all().all() and (formed > 0).all().all()
    assert (formed["mkt"] + formed["bond"] - 1).abs().max() < 1e-12


@pytest.mark.parametrize("name", ASSETS)
@pytest.mark.parametrize("month", [0, 1, 35, 36, 50, 82, 83])
def test_R5_one_return_moves_the_weights_of_the_36_months_after_it_and_no_others(name, month):
    # The return of month m is in the window of the weights dated m+1 to m+36. It is not in the window of the
    # weights dated m, so the last month of the table (83) moves nothing. Month 0 moves only the first weights.
    data = made_up_market(1950, 1956)  # 84 months, so weights are dated 36 to 83
    other = with_one_return(data, name, month, data.series(name).iloc[month] + 0.07)
    expected = [t for t in range(WINDOW, 84) if month + 1 <= t <= month + WINDOW]
    mine_before, mine_after = (table_of_weights(rules_on(each), data.calendar) for each in (data, other))
    assert months_that_differ(mine_before, mine_after) == expected
    assert months_that_differ(coder_weights(data), coder_weights(other)) == expected


def test_R5_the_weights_of_a_month_do_not_wait_for_the_return_of_that_month():
    # With nothing known after month c, the weights dated c+1 are still formed, from months c-35 to c, and are
    # what they are with the whole table. The weights dated c+2 need month c+1, so they and all later ones are empty.
    data = made_up_market(1950, 1959)
    full = coder_weights(data)
    for last_known in (35, 36, 60, 118):
        expected = full.copy()
        expected.iloc[last_known + 2 :] = math.nan
        assert months_that_differ(coder_weights(cut_after(data, data.calendar[last_known])), expected) == []


def test_no_weight_depends_on_a_later_return():
    # The weights dated up to c+1 use nothing after month c: they stay when later values turn to garbage, one
    # series at a time, and when the later months do not exist at all.
    data = made_up_market(1950, 1959)
    full = coder_weights(data)
    for last_known in (40, 75, 110):
        settled = last_known + 2
        for name in (*ASSETS, "rf"):
            garbled = coder_weights(poison_after(data, data.calendar[last_known], name))
            assert months_that_differ(full.iloc[:settled], garbled.iloc[:settled]) == []
        shorter = coder_weights(MarketData(table_of(data).iloc[: last_known + 1], "monthly"))
        assert months_that_differ(full.iloc[: last_known + 1], shorter) == []


def test_R3_the_bill_rate_moves_no_weight():
    # mkt and bond reach the code as returns over the bill rate. The volatility is taken of them as they are:
    # nothing is added back and nothing more is taken off, so another bill rate, or none at all, changes no weight.
    data = made_up_market(1950, 1959)
    usual = coder_weights(data)
    months = len(data.calendar)
    other_bill_rates = {
        "none": np.zeros(months),
        "5% every month": np.full(months, 0.05),
        "0% and 3% in turn": 0.03 * (np.arange(months) % 2),
        "0.00% to 0.04%, far below any return": 0.0001 * (np.arange(months) % 5),
        "below zero, -1% and -3% in turn": -0.01 - 0.02 * (np.arange(months) % 2),
        "high in the wild months of stocks": 0.5 * data.series("mkt").abs().to_numpy(),
        "not known": np.full(months, math.nan),
    }
    for what, bills in other_bill_rates.items():
        assert months_that_differ(usual, coder_weights(changed(data, rf=bills))) == [], f"bill rate: {what}"


def test_R3_R6_stocks_and_bonds_are_treated_alike():
    data = made_up_market(1950, 1959)
    usual = coder_weights(data)
    swapped = coder_weights(changed(data, mkt=data.series("bond"), bond=data.series("mkt")))
    assert months_that_differ(usual, swapped.rename(columns={"mkt": "bond", "bond": "mkt"})) == []
    # Two assets with the same returns have the same volatility: half in each.
    twins = coder_weights(changed(data, bond=data.series("mkt")))
    assert_weights(twins, [None] * 36 + [(0.5, 0.5)] * (len(data.calendar) - 36))


def test_A2_the_average_of_the_window_is_taken_off():
    # One more percent in every month moves no return away from the average of its window, so no volatility
    # changes. A root of the average squared return would change.
    data = made_up_market(1950, 1959)
    usual = coder_weights(data)
    assert months_that_differ(usual, coder_weights(changed(data, bond=data.series("bond") + 0.01))) == []
    assert months_that_differ(usual, coder_weights(changed(data, mkt=data.series("mkt") - 0.02))) == []


def test_R6_one_over_the_volatility_not_over_its_square():
    data = made_up_market(1950, 1959)
    usual = coder_weights(data)
    # Three times every return: both raw weights fall to a third, and their shares stay.
    tripled = coder_weights(changed(data, mkt=3 * data.series("mkt"), bond=3 * data.series("bond")))
    assert months_that_differ(usual, tripled) == []
    # Twice the returns of stocks alone: their raw weight halves, so w becomes (w/2) / (w/2 + 1 - w) = w / (2 - w).
    doubled = coder_weights(changed(data, mkt=2 * data.series("mkt")))
    expected = pd.DataFrame({"mkt": usual["mkt"] / (2 - usual["mkt"]), "bond": 1 - usual["mkt"] / (2 - usual["mkt"])})
    assert months_that_differ(doubled, expected) == []


def test_R5_a_missing_return_means_no_portfolio_while_it_is_in_the_window():
    # Bonds have no return in month 50. It is in the window of the weights dated 51 to 86: no portfolio there,
    # for either asset. The weights dated 50 do not use month 50, and those dated 87 no longer do.
    data = with_one_return(made_up_market(1950, 1959), "bond", 50, math.nan)
    mine = rules_on(data)
    assert [t for t, pair in enumerate(mine) if pair is None] == [*range(36), *range(51, 87)]
    assert_weights(coder_weights(data), mine)


def test_R5_no_portfolio_until_both_assets_have_36_returns():
    # Bonds from January 1926, stocks only from July 1926. A portfolio of bonds alone is no portfolio of the
    # rules: the first weights are dated July 1929 and the first position is held in August 1929.
    data = made_up_market(1926, 1932)
    stocks = data.series("mkt")
    stocks.iloc[:6] = math.nan
    data = changed(data, mkt=stocks)
    mine = rules_on(data)
    assert [t for t, pair in enumerate(mine) if pair is None] == list(range(42))
    assert_weights(coder_weights(data), mine)
    assert f"{whole_case(data).held.index[0]:%Y-%m}" == "1929-08"


def test_R4_to_R7_every_month_of_a_made_up_market_from_1924_to_2014():
    data = made_up_market(1924, 2014)
    assert_weights(coder_weights(data), rules_on(data))


# The whole case: the code, the fields of spec.yaml and the engine together.


def test_the_whole_case_gives_the_hand_worked_returns():
    run = whole_case(hand_data())
    assert_hand_run(run)
    assert_run(run, run_by_the_rules(hand_data()))


def test_the_whole_case_on_a_made_up_market_with_years_before_and_after_the_sample():
    # Positions from February 1927 to December 2014. The slope on the 60/40 mix comes from 1929 to 2009 alone
    # and is used unchanged in 1927, 1928 and 2010 to 2014.
    data = made_up_market(1924, 2014)
    expected = run_by_the_rules(data)
    assert [f"{month:%Y-%m}" for month in expected["months"][[0, -1]]] == ["1927-02", "2014-12"]
    assert_run(run_weights(SPEC, table_of_weights(rules_on(data), data.calendar), table_of(data)[ASSETS]), expected)
    assert_run(whole_case(data), expected)


# Added in stage two, with the code there. Each closes a hole: a wrong version of the code that passed every test
# above and every test of the coder. review.md, "Stage two", names the wrong versions.


def test_stage_two_R3_the_code_itself_ignores_a_bill_rate_it_can_see():
    # Since rf left the field series, case_view takes it away before the code runs, so the tests above that change
    # the bill rate can no longer fail. Here the code gets the table with rf still in it.
    the_code_must_be_there()
    data = made_up_market(1950, 1959)
    compute = load_weights_function(CASE)
    bare = MarketData(table_of(data)[ASSETS], "monthly")
    assert months_that_differ(compute(bare), compute(data)) == []
    assert_weights(compute(data), rules_on(data))


@pytest.mark.parametrize("size", [0.001, 10.0])
def test_stage_two_R6_no_floor_and_no_ceiling_on_a_volatility(size):
    # Every return a thousandth as large, or ten times as large: a common factor cancels in R7.
    data = made_up_market(1950, 1959)
    other = changed(data, mkt=size * data.series("mkt"), bond=size * data.series("bond"))
    assert months_that_differ(coder_weights(data), coder_weights(other)) == []


@pytest.mark.parametrize(("stocks", "bonds", "expected"), [(0.1, 0.001, (1 / 101, 100 / 101)), (0.001, 0.1, (100 / 101, 1 / 101))])
def test_stage_two_R7_no_limit_on_a_weight(stocks, bonds, expected):
    # Volatilities of 100 to 1, one way and the other, so the weights are 1/101 and 100/101.
    data = monthly([stocks, -stocks] * 30, [bonds, -bonds] * 30)
    assert_weights(coder_weights(data), [None] * 36 + [expected] * 24)


@pytest.mark.parametrize("name", ASSETS)
def test_stage_two_R5_a_return_of_exactly_zero_is_a_return(name):
    data = with_one_return(made_up_market(1950, 1959), name, 50, 0.0)
    assert_weights(coder_weights(data), rules_on(data))


def test_stage_two_R4_to_R7_every_month_from_1926_to_2025():
    # The real data run through 2025. The made-up market above stops in 2014.
    data = made_up_market(1926, 2025)
    assert_weights(coder_weights(data), rules_on(data))


# The code asks whether the volatility is above zero. A rolling deviation that has seen other returns before can come
# out near 0.000000001 when all 36 returns are equal, and then the code puts almost everything into that asset.
OPEN_FINDING = pytest.mark.xfail(strict=True, reason="stage two, finding 1: open until the rule is written and the guard is changed")


@pytest.mark.parametrize(
    ("name", "value"), [("mkt", 0.0), ("bond", 0.0), ("bond", 0.01), pytest.param("mkt", 0.01, marks=OPEN_FINDING)]
)
def test_stage_two_R5_R6_a_volatility_of_zero_gives_no_portfolio(name, value):
    # Not in the rules when this was written; review.md proposes it. One over zero is no weight, and R6 wants both
    # weights positive. The returns of months 40 to 79 are all equal, so the windows of the weights dated 76 to 80
    # (the first is months 40 to 75, the last months 44 to 79) have no spread. All other months follow the rules.
    data = made_up_market(1950, 1959)
    series = data.series(name)
    series.iloc[40:80] = value
    data = changed(data, **{name: series})
    weights = coder_weights(data)
    assert weights.iloc[76:81].isna().all().all()
    formed = [*range(36, 76), *range(81, 120)]
    stocks, bonds = data.series("mkt").tolist(), data.series("bond").tolist()
    mine = [weights_by_the_rules(stocks[t - 36 : t + 1], bonds[t - 36 : t + 1])[36] for t in formed]
    np.testing.assert_allclose(weights.iloc[formed].to_numpy(), np.array(mine), rtol=0, atol=NEAR)
