"""The breaker's tests for neely2014. Written in stage one, before any code for the case existed.

What the case returns for the end of each month t: the weight in stocks of the investor who forecasts next month's
premium with the moving-average signal, less the weight of the control investor who uses the average of past premiums
(rules R1 to R14 of spec.yaml). The engine holds that difference during month t+1.

In this file:

1. own_computation: my own computation of the weights from the rules, one month at a time, in plain loops.
2. Tables built by hand. Every weight in them is worked out in the comments, without own_computation.
3. Made-up markets from pot.synth.market. There the code must give the weights of own_computation in every month.
4. Attacks: later months removed, spoilt or cut off, one input changed, the index ending before the returns do.
5. The whole case through the engine, and the engine alone on the weights worked by hand.

A test whose name begins with test_mine_ does not run the case's code. It checks my own numbers: against the hand-worked
ones, against least squares, against the engine, and that the made-up data reach the corners they are meant to reach.

Months are written (year, month). "Odd" and "even" months are those with an odd or an even number: January is odd.
"""

import functools
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pot.market.data import MarketData, case_view, cut_after, poison_after
from pot.market.engine import run_weights
from pot.market.rules import load_market_rules
from pot.market.runner import case_weights, load_weights_function, run_market_case
from pot.market.spec import load_market_spec
from pot.synth.market import make_market

CASE = Path(__file__).parent
SPEC = load_market_spec(CASE / "spec.yaml")
CLOSE = 1e-9  # weights are of the order of one: rounding is far smaller than this, a wrong rule far larger
UNCHANGED = load_market_rules().comparison_tolerance  # the project's own bound for "this weight did not change"
EMPTY = float("nan")


# ---------------------------------------------------------------------------------------------------------------------
# 1. My own computation
# ---------------------------------------------------------------------------------------------------------------------


def own_computation(mkt: pd.Series, level: pd.Series) -> pd.DataFrame:
    """The weights by the rules of spec.yaml, with every step kept. One row per month.

    signal        S(t), R4 and R5
    pair_signal   S(t-1) where month t is in the regression window of R7, else empty
    forecast      f(t), R7 and R8
    variance      v(t), R9
    average       h(t), R11
    raw_signal    f(t) / (5 v(t)), R10, before the limits
    raw_control   h(t) / (5 v(t)), R12, before the limits
    weight        the difference of the two after the limits, R13, empty before December 1965, R14
    """
    r = [float(value) for value in mkt.to_numpy()]
    p = [float(value) for value in level.to_numpy()]
    month = [(date.year, date.month) for date in mkt.index]
    n, gone = len(r), math.isnan

    # R4, R5: the level against the plain mean of the nine levels that end with it. Equal counts as a buy.
    s = [EMPTY] * n
    for t in range(8, n):
        nine = p[t - 8 : t + 1]
        if not any(gone(value) for value in nine):
            s[t] = 1.0 if p[t] >= math.fsum(nine) / 9.0 else 0.0

    # R7, R11: where the two growing windows begin.
    december_1950 = month.index((1950, 12)) if (1950, 12) in month else None
    if december_1950 is not None and not gone(s[december_1950]):
        first_average = december_1950  # the control's average begins with December 1950
        first_premium = december_1950 + 1  # the regression's first premium is January 1951, paired with S of December 1950
    else:  # the series begin too late for S of December 1950
        first_average = next((t for t in range(n) if not gone(r[t]) and not gone(s[t])), None)
        first_premium = next((t for t in range(1, n) if not gone(r[t]) and not gone(s[t - 1])), None)

    rows = []
    for t in range(n):
        row = dict.fromkeys(("pair_signal", "forecast", "variance", "average", "raw_signal", "raw_control", "weight"), EMPTY)
        row["signal"] = s[t]
        if first_premium is not None and t >= first_premium:
            row["pair_signal"] = s[t - 1]
            # R7, R8: the least-squares line through points that lie at S = 0 and S = 1 only passes through the mean of
            # each group, so the forecast is the mean premium of the months that followed the same signal as today's.
            # With one group empty there is no slope, and the forecast is the mean of all of them (A5).
            pairs = [(s[k - 1], r[k]) for k in range(first_premium, t + 1)]
            whole = not any(gone(before) or gone(premium) for before, premium in pairs)  # no rule covers a hole
            if whole and not gone(s[t]):
                alike = [premium for before, premium in pairs if before == s[t]]
                chosen = alike if alike else [premium for _, premium in pairs]
                row["forecast"] = math.fsum(chosen) / len(chosen)
        if t >= 59:
            # R9: the sixty months that end with t, around their own mean, divided by 59.
            sixty = r[t - 59 : t + 1]
            if not any(gone(value) for value in sixty):
                mean = math.fsum(sixty) / 60.0
                row["variance"] = math.fsum((value - mean) ** 2 for value in sixty) / 59.0
        if first_average is not None and t >= first_average:
            # R11: the plain mean of every premium from the first month of the window through t.
            since = r[first_average : t + 1]
            if not any(gone(value) for value in since):
                row["average"] = math.fsum(since) / len(since)
        f, v, h = row["forecast"], row["variance"], row["average"]
        if month[t] >= (1965, 12) and not (gone(f) or gone(v) or gone(h)):  # R14
            row["raw_signal"] = f / (5.0 * v)  # R10
            row["raw_control"] = h / (5.0 * v)  # R12: the same variance
            # R13: each weight into 0 to 1.5 on its own, and only then the difference. Nothing is shifted.
            row["weight"] = min(max(row["raw_signal"], 0.0), 1.5) - min(max(row["raw_control"], 0.0), 1.5)
        rows.append(row)
    return pd.DataFrame(rows, index=mkt.index)


def own_steps(data: MarketData) -> pd.DataFrame:
    return own_computation(data.series("mkt"), data.series("gw_index"))


def own_weights(data: MarketData) -> pd.Series:
    return own_steps(data)["weight"]


def weights_of_the_case(data: MarketData) -> pd.Series:
    """What the case's own code returns, given what the engine lets it see. The engine's checks of the shape apply."""
    return case_weights(SPEC, load_weights_function(CASE), case_view(SPEC, data))["mkt"]


def months_of(dates) -> list:
    return [(date.year, date.month) for date in dates]


def table_of(data: MarketData) -> pd.DataFrame:
    return pd.DataFrame({name: data.series(name) for name in data.series_names}, index=data.calendar)


def assert_weights(actual: pd.Series, expected: pd.Series, tolerance: float = CLOSE) -> None:
    """The same months are empty, and in all others the weights agree."""
    assert actual.index.equals(expected.index)
    a, e = actual.to_numpy(dtype=float), expected.to_numpy(dtype=float)
    label = [f"{date:%Y-%m}" for date in expected.index]
    unasked = [label[i] for i in np.flatnonzero(~np.isnan(a) & np.isnan(e))]
    assert not unasked, f"{len(unasked)} weights in months where the rules give none, the first in {unasked[0]}"
    absent = [label[i] for i in np.flatnonzero(np.isnan(a) & ~np.isnan(e))]
    assert not absent, f"{len(absent)} months without a weight where the rules give one, the first is {absent[0]}"
    wrong = np.flatnonzero(np.abs(a - e) > tolerance)
    assert not len(wrong), (
        f"{len(wrong)} of {int((~np.isnan(e)).sum())} weights differ, the first in {label[wrong[0]]}: "
        f"{a[wrong[0]]!r} where the rules give {e[wrong[0]]!r}"
    )


def assert_hand_worked(weights: pd.Series, by_hand: dict) -> None:
    """Every month from the first hand-worked one on has its hand-worked weight, and every earlier month is empty."""
    expected = pd.Series([by_hand.get(month, EMPTY) for month in months_of(weights.index)], index=weights.index)
    assert months_of(weights.index[weights.index >= expected.first_valid_index()]) == sorted(by_hand)
    assert_weights(weights, expected)


# ---------------------------------------------------------------------------------------------------------------------
# 2. Tables built by hand
# ---------------------------------------------------------------------------------------------------------------------


def month_ends(first_year: int, count: int) -> pd.DatetimeIndex:
    """Months from January of the year, each dated on its last calendar day, as the project dates real months."""
    return pd.DatetimeIndex(pd.date_range(f"{first_year}-01-31", periods=count, freq="ME"), freq=None)


def up_and_down(dates: pd.DatetimeIndex, odd: float = 0.05, even: float = -0.03) -> np.ndarray:
    """A premium of `odd` in odd months and of `even` in even months."""
    return np.where(dates.month % 2 == 1, odd, even)


def hand_table(dates: pd.DatetimeIndex, mkt, level) -> MarketData:
    return MarketData(pd.DataFrame({"mkt": mkt, "gw_index": level}, index=dates), "monthly")


# In the hand tables the premium is +5% in odd months and -3% in even months, but for the months a table names. Any sixty
# such months in a row hold thirty of each: mean 0.01, every month 0.04 away from it, so the variance of R9 is
# 60 x 0.0016 / 59 = 0.096 / 59.
# A weight before limits is its forecast divided by 5 x 0.096 / 59 = 0.48 / 59, that is, its forecast times K.
K = 59 / 0.48  # 122.9

# The average premium of k months in a row that begin with an odd month: 0.01 if k is even, and 0.01 + 0.04 / k if k is
# odd (one more month of +5% than of -3%: the sum is 0.01 k + 0.04).


def saw_table(odd: float = 0.05, even: float = -0.03) -> MarketData:
    """January 1961 to June 1966. The index ends every even month at 110 and every odd month at 100."""
    dates = month_ends(1961, 66)
    return hand_table(dates, up_and_down(dates, odd, even), np.where(dates.month % 2 == 0, 110.0, 100.0))


# The saw table by hand.
#
# Signal (R4, R5). Nine months that end in an even month hold five levels of 110 and four of 100: their mean is
# 950 / 9 = 105.6 and the level is 110, so S = 1. Nine months that end in an odd month: mean 940 / 9 = 104.4, level
# 100, so S = 0. The first nine months end in September 1961, so that is the first signal, a 0.
#
# Where the windows begin. The table begins in 1961, too late for December 1950. R7: the first month s with r(s) and
# S(s-1) is October 1961. R11: the first month with r and S is September 1961.
#
# Forecast (R7, R8). A month after S = 1 is an odd month, with +5%; a month after S = 0 is an even month, with -3%. So
# the forecast is 0.05 at the end of every even month and -0.03 at the end of every odd month.
# Before limits (R10) that is 0.05 K = 6.1 or -0.03 K = -3.7: after limits (R13), 1.5 in even months and 0 in odd ones.
#
# Control (R11, R12). The average runs from September 1961, an odd month. Through December 1965 that is 52 months:
# 0.01. Through January 1966, 53 months: 0.57 / 53. Then 54: 0.01; 55: 0.59 / 55; 56: 0.01; 57: 0.61 / 57; 58: 0.01.
# Times K that is between 1.229 and 1.322, inside the limits.
#
# The first weight is dated December 1965 (R14). It is also the first month with sixty months behind it.
SAW_WEIGHTS = {
    (1965, 12): 1.5 - 0.01 * K,  # 0.2708
    (1966, 1): 0.0 - 0.57 / 53 * K,  # -1.3219
    (1966, 2): 1.5 - 0.01 * K,
    (1966, 3): 0.0 - 0.59 / 55 * K,  # -1.3186
    (1966, 4): 1.5 - 0.01 * K,
    (1966, 5): 0.0 - 0.61 / 57 * K,  # -1.3154
    (1966, 6): 1.5 - 0.01 * K,
}
# What the difference earns (R13, R15): the weight dated t times the premium of month t+1. Nothing is earned before
# January 1966, and the weight dated June 1966 earns nothing inside the table.
SAW_RETURNS = {
    (1966, 1): (1.5 - 0.01 * K) * 0.05,  # 0.0135
    (1966, 2): (0.0 - 0.57 / 53 * K) * -0.03,  # 0.0397
    (1966, 3): (1.5 - 0.01 * K) * 0.05,
    (1966, 4): (0.0 - 0.59 / 55 * K) * -0.03,  # 0.0396
    (1966, 5): (1.5 - 0.01 * K) * 0.05,
    (1966, 6): (0.0 - 0.61 / 57 * K) * -0.03,  # 0.0395
}


def no_slope_table() -> MarketData:
    """January 1961 to June 1966. The index climbs by 1 a month to 160 in January 1966, falls to 50 for three months,
    and ends at 200 and 201. The premium goes up and down as in the saw table."""
    dates = month_ends(1961, 66)
    level = [100.0 + i for i in range(61)] + [50.0, 50.0, 50.0, 200.0, 201.0]
    return hand_table(dates, up_and_down(dates), level)


# The no-slope table by hand.
#
# Signal. While the index climbs by 1 a month it stands 4 above the mean of its last nine levels: S = 1 from September
# 1961 through January 1966. February 1966: the nine levels are 153 to 160 and 50, mean 1302 / 9 = 144.7, level 50:
# S = 0. March: 154 to 160, 50, 50: mean 133.2, S = 0. April: 155 to 160 and three times 50: mean 121.7, S = 0.
# May: 156 to 160, three times 50, and 200: mean 126.7, level 200, S = 1. June: 157 to 160, three times 50, 200 and 201:
# mean 131.7, S = 1.
#
# The regression's months begin with October 1961, an even month, and the control's average with September 1961.
# Sum of the premiums from October 1961: through December 1965, 51 months, 25 odd and 26 even: 1.25 - 0.78 = 0.47.
# Through January 1966: 0.52 (52 months). Through February 1966: 0.49 (53 months).
#
# December 1965, S = 1, and every earlier signal was 1: the forecast is the mean of all 51 premiums, 0.47 / 51.
# January 1966, the same: 0.52 / 52 = 0.01.
# February 1966, S = 0, and still every earlier signal was 1. There is no month that followed a 0, so no slope: the
#   forecast is the mean of all 53 premiums, 0.49 / 53 (R8, A5). Half of that mean, or an empty weight, is wrong.
# March 1966, S = 0: one month has followed a 0, March itself, with +5%: the forecast is 0.05, before limits 6.1, so 1.5.
# April 1966, S = 0: March and April followed a 0: (0.05 - 0.03) / 2 = 0.01.
# May 1966, S = 1: the months that followed a 1 are still October 1961 to February 1966: 0.49 / 53.
# June 1966, S = 1: June followed May's 1, with -3%: (0.49 - 0.03) / 54 = 0.46 / 54.
#
# The control's average is that of the saw table: 0.01, 0.57 / 53, 0.01, 0.59 / 55, 0.01, 0.61 / 57, 0.01.
# Apart from March's 6.1 every weight before limits lies between 1.04 and 1.33.
NO_SLOPE_WEIGHTS = {
    (1965, 12): (0.47 / 51 - 0.01) * K,  # -0.0964
    (1966, 1): (0.01 - 0.57 / 53) * K,  # -0.0928
    (1966, 2): (0.49 / 53 - 0.01) * K,  # -0.0928
    (1966, 3): 1.5 - 0.59 / 55 * K,  # 0.1814
    (1966, 4): (0.01 - 0.01) * K,  # 0
    (1966, 5): (0.49 / 53 - 0.61 / 57) * K,  # -0.1790
    (1966, 6): (0.46 / 54 - 0.01) * K,  # -0.1821
}


def fixed_start_table() -> MarketData:
    """January 1949 to June 1966, so the fixed months of R7, R11 and R14 are all inside.

    The index climbs by 1 a month, but June 1955 ends 10 lower than its place in the climb. The premium is 10% in every
    month through October 1950, 20% in November 1950, -17% in December 1950 and 23% in January 1951. From February 1951
    it goes up and down as in the saw table.
    """
    dates = month_ends(1949, 210)
    month = months_of(dates)
    level = np.array([100.0 + i for i in range(210)])
    level[month.index((1955, 6))] -= 10.0
    mkt = up_and_down(dates)
    mkt[: month.index((1950, 11))] = 0.10
    mkt[month.index((1950, 11))] = 0.20
    mkt[month.index((1950, 12))] = -0.17
    mkt[month.index((1951, 1))] = 0.23
    return hand_table(dates, mkt, level)


# The fixed-start table by hand.
#
# Signal. The climbing index stands 4 above its nine-month mean, S = 1, from September 1949 on. In June 1955 the mean
# of the nine levels is 4 + 10 / 9 = 5.1 below the climb and the level is 10 below it: S = 0. In the eight months after,
# the low level only pulls the mean down: S = 1. So S of December 1950 exists, and S is 0 in June 1955 alone.
#
# Regression (R7): the premiums from January 1951, whatever came before. The fifteen years 1951 to 1965 of +5% and -3%
# would add up to 90 x 0.05 - 90 x 0.03 = 1.80; January 1951 has 0.23 in place of 0.05, so they add up to 1.98.
# One month followed a 0: July 1955, with +5%. The other months followed a 1.
# Control (R11): the premiums from December 1950, which is -0.17, so through December 1965 they add up to 1.81.
#
# December 1965, S = 1: 179 months followed a 1, sum 1.98 - 0.05 = 1.93. Forecast 1.93 / 179 = 0.010782.
#   Average: 181 months, 1.81 / 181 = 0.01.
# January 1966 (+5%): forecast 1.98 / 180, average 1.86 / 182.
# February 1966 (-3%): forecast 1.95 / 181, average 1.83 / 183 = 0.01.
# March: 2.00 / 182 and 1.88 / 184. April: 1.97 / 183 and 0.01. May: 2.02 / 184 and 1.90 / 186. June: 1.99 / 185 and 0.01.
# The variance is that of the saw table from December 1965 on: its sixty months all lie after January 1961.
# Before limits every weight lies between 1.22 and 1.36.
#
# What a wrong start would give in December 1965, where the right weight is 0.0961:
#   the average from January 1951: (1.93 / 179 - 1.98 / 180) K = -0.027; from November 1950: (... - 2.01 / 182) K = -0.032
#   the regression from December 1950: (1.76 / 180 - 0.01) K = -0.027; from February 1951: (1.70 / 178 - 0.01) K = -0.055
#   everything from the table's first month: the 10% months of 1949 and 1950 push both weights to the upper limit: 0.
FIXED_START_WEIGHTS = {
    (1965, 12): (1.93 / 179 - 0.01) * K,  # 0.0961
    (1966, 1): (1.98 / 180 - 1.86 / 182) * K,  # 0.0959
    (1966, 2): (1.95 / 181 - 0.01) * K,  # 0.0951
    (1966, 3): (2.00 / 182 - 1.88 / 184) * K,  # 0.0948
    (1966, 4): (1.97 / 183 - 0.01) * K,  # 0.0940
    (1966, 5): (2.02 / 184 - 1.90 / 186) * K,  # 0.0938
    (1966, 6): (1.99 / 185 - 0.01) * K,  # 0.0930
}


def variance_table() -> MarketData:
    """January 1960 to February 1966: the saw table begun a year earlier, with two months that stand out.

    December 1960 earns +21% and January 1961 earns -19%. Seen from December 1965, the first lies just outside the sixty
    months of R9 and the second is the oldest month inside.
    """
    dates = month_ends(1960, 74)
    month = months_of(dates)
    mkt = up_and_down(dates)
    mkt[month.index((1960, 12))] = 0.21
    mkt[month.index((1961, 1))] = -0.19
    return hand_table(dates, mkt, np.where(dates.month % 2 == 0, 110.0, 100.0))


# The variance table by hand.
#
# Signal: the saw's, 1 in even months and 0 in odd months, from September 1960. The control's average begins with
# September 1960 and the regression's months with October 1960. Sixty months are behind December 1964 already, but no
# weight is dated before December 1965 (R14).
#
# December 1965, S = 1.
#   Variance (R9): the sixty months are January 1961 to December 1965: 29 odd months at +0.05, 30 even months at -0.03,
#   and January 1961 at -0.19. Sum 1.45 - 0.90 - 0.19 = 0.36, mean 0.006. Sum of squares 29 x 0.0025 + 30 x 0.0009 +
#   0.0361 = 0.1356; around the mean that is 0.1356 - 60 x 0.006 x 0.006 = 0.13344. Variance 0.13344 / 59, and five
#   times the variance is 0.6672 / 59.
#   Control: September 1960 to December 1965 is 64 months. As a plain saw they would add up to 0.64. December 1960 is
#   0.24 higher than the saw and January 1961 is 0.24 lower, so the sum stays 0.64 and the average is 0.01.
#   Before limits 0.01 x 59 / 0.6672 = 0.884.
#   With the signal: the months after a 1 are the odd months from November 1960, thirty at +0.05 and January 1961 at
#   -0.19: mean 1.31 / 31 = 0.042, before limits 3.7, limited to 1.5.
#   Weight 1.5 - 0.59 / 0.6672 = 0.6157.
#   With the sixty months moved or cut so that January 1961 is not among them and December 1960 neither (59 months, or
#   the window that ends with January 1966), only plain months are left, and the weight would be the saw's 0.2708.
#   With December 1960 among them as well (61 months, or the window that ends with November 1965) the variance is
#   larger still, and the weight is above 0.81.
# January 1966, S = 0. The sixty months are February 1961 to January 1966, thirty of each kind: the saw's variance.
#   Control: 65 months, sum 0.64 + 0.05 = 0.69. With the signal: the months after a 0 are the even months from October
#   1960, 31 at -0.03 and December 1960 at +0.21: mean -0.72 / 32, below zero, so 0. Weight -(0.69 / 65) K = -1.3048.
# February 1966, S = 1: the saw's variance, the control's average 0.66 / 66 = 0.01, and 1.5 with the signal: 0.2708.
VARIANCE_WEIGHTS = {
    (1965, 12): 1.5 - 0.59 / 0.6672,  # 0.6157
    (1966, 1): 0.0 - 0.69 / 65 * K,  # -1.3048
    (1966, 2): 1.5 - 0.01 * K,  # 0.2708
}

TIE, SELL_BY_NINE, BUY_BY_NINE = (1966, 1), (1966, 12), (1967, 11)


def edges_table() -> MarketData:
    """January 1961 to December 1967: the saw table ten times as high, and longer, with three months set by hand.

    January 1966 ends at 1050, December 1966 at 1046 and November 1967 at 1052.
    """
    dates = month_ends(1961, 84)
    month = months_of(dates)
    level = np.where(dates.month % 2 == 0, 1100.0, 1000.0)
    for when, value in ((TIE, 1050.0), (SELL_BY_NINE, 1046.0), (BUY_BY_NINE, 1052.0)):
        level[month.index(when)] = value
    return hand_table(dates, up_and_down(dates), level)


# The edges table by hand. Each of the three months has the plain saw in the nine months before it.
#
# January 1966, level 1050. The eight levels before it are four of 1000 and four of 1100, sum 8400. With 1050 the nine
#   add up to 9450, mean 1050: the level EQUALS the mean, so S = 1 (R5). Last eight months only: 8450 / 8 = 1056: sell.
#   Last ten (one more 1100): 10550 / 10 = 1055: sell.
# December 1966, level 1046. Before it, from the newest: 1000, 1100, 1000, 1100, 1000, 1100, 1000, then 1100, then 1000.
#   Nine: (7300 + 1100 + 1046) / 9 = 1049.6: the level is lower, S = 0. Eight: (7300 + 1046) / 8 = 1043.3: buy.
#   Ten: (9446 + 1000) / 10 = 1044.6: buy.
# November 1967, level 1052. Before it: 1100, 1000, 1100, 1000, 1100, 1000, 1100, then 1000, then 1100.
#   Nine: (7400 + 1000 + 1052) / 9 = 1050.2: S = 1. Eight: (7400 + 1052) / 8 = 1056.5: sell. Ten: 10552 / 10 = 1055.2: sell.
# In every other month the saw's signal stands: one level that is 50 or so off moves a nine-month mean by 6, and the
#   saw's level is 44 or more away from its mean.
#
# Forecast. The months after S = 1 had +5% and the months after S = 0 had -3%, except the three months after the three
# set by hand. So after a 1 the mean stays above 0.045 (before limits 5.5: the weight is 1.5), and after a 0 it stays
# below -0.027 (the weight is 0).
# Control. As in the saw table: the average begins with September 1961, so over its first k months it is 0.01 (k even)
# or 0.01 + 0.04 / k (k odd). Through December 1965, k = 52.
def edges_weights() -> dict:
    by_hand, k = {}, 52
    for year, month in [(1965, 12)] + [(year, month) for year in (1966, 1967) for month in range(1, 13)]:
        signal = 1.0 if month % 2 == 0 else 0.0
        signal = {TIE: 1.0, SELL_BY_NINE: 0.0, BUY_BY_NINE: 1.0}.get((year, month), signal)
        average = 0.01 if k % 2 == 0 else 0.01 + 0.04 / k
        by_hand[(year, month)] = 1.5 * signal - average * K
        k += 1
    return by_hand


# The three months, written out: January 1966 is k = 53, December 1966 is k = 64, November 1967 is k = 75.
EDGES_BY_NAME = {
    TIE: 1.5 - 0.57 / 53 * K,  # 0.1781. Were the tie a sell: -1.3219
    SELL_BY_NINE: 0.0 - 0.01 * K,  # -1.2292. Were it a buy: 0.2708
    BUY_BY_NINE: 1.5 - 0.79 / 75 * K,  # 0.2053. Were it a sell: -1.2947
}

HAND_TABLES = {
    "saw": (saw_table, SAW_WEIGHTS),
    "no_slope": (no_slope_table, NO_SLOPE_WEIGHTS),
    "fixed_start": (fixed_start_table, FIXED_START_WEIGHTS),
    "variance": (variance_table, VARIANCE_WEIGHTS),
    "edges": (edges_table, edges_weights()),
}


@pytest.mark.parametrize("name", HAND_TABLES)
def test_mine_own_computation_gives_the_hand_worked_weights(name):
    table, by_hand = HAND_TABLES[name]
    assert_hand_worked(own_weights(table()), by_hand)


def test_mine_the_three_months_of_the_edges_table_are_what_the_comments_say():
    data, by_hand = edges_table(), edges_weights()
    level, month = data.series("gw_index"), months_of(data.calendar)
    for when, nine, eight_and_ten in ((TIE, 1.0, 0.0), (SELL_BY_NINE, 0.0, 1.0), (BUY_BY_NINE, 1.0, 0.0)):
        t = month.index(when)
        assert by_hand[when] == pytest.approx(EDGES_BY_NAME[when], abs=1e-12)
        assert float(level.iloc[t] >= level.iloc[t - 8 : t + 1].mean()) == nine
        assert float(level.iloc[t] >= level.iloc[t - 7 : t + 1].mean()) == eight_and_ten
        assert float(level.iloc[t] >= level.iloc[t - 9 : t + 1].mean()) == eight_and_ten
    tie = month.index(TIE)
    assert level.iloc[tie] == level.iloc[tie - 8 : tie + 1].sum() / 9  # an exact tie: "greater than" alone would sell


def test_R5_R7_R8_R10_to_R13_the_saw_table_month_by_month():
    assert_hand_worked(weights_of_the_case(saw_table()), SAW_WEIGHTS)


def test_R8_A5_without_a_slope_the_forecast_is_the_mean_of_all_premiums():
    assert_hand_worked(weights_of_the_case(no_slope_table()), NO_SLOPE_WEIGHTS)


def test_R7_R11_R14_the_windows_begin_in_1950_and_1951_and_the_weights_in_december_1965():
    assert_hand_worked(weights_of_the_case(fixed_start_table()), FIXED_START_WEIGHTS)


def test_R9_the_variance_is_of_the_sixty_months_that_end_with_t():
    assert_hand_worked(weights_of_the_case(variance_table()), VARIANCE_WEIGHTS)


def test_R4_R5_nine_months_and_a_tie_is_a_buy():
    assert_hand_worked(weights_of_the_case(edges_table()), edges_weights())


def test_R13_each_investor_is_limited_on_its_own_before_the_difference():
    # The saw table with a premium of +3% and -1%. Mean 0.01 again, but each month only 0.02 away from it: the variance
    # is 60 x 0.0004 / 59, and a weight before limits is its forecast times 59 / 0.12 = 491.7.
    # Control: its average is 0.01 or a little more, before limits 4.9 or more: limited to 1.5 in every month.
    # With the signal: after S = 1 the forecast is 0.03, before limits 14.75: limited to 1.5. Difference 0.
    # After S = 0 the forecast is -0.01, below zero: limited to 0. Difference -1.5.
    # Limits put on the difference instead would give 14.75 - 4.92 = 9.8, cut to 1.5, in even months.
    high = {month: 0.0 if month[1] % 2 == 0 else -1.5 for month in SAW_WEIGHTS}
    assert_hand_worked(weights_of_the_case(saw_table(odd=0.03, even=-0.01)), high)
    # The saw table with +1% and -3%. Mean -0.01, and the same variance. The control's average is -0.01 + 0.02 / k for
    # an odd number k of months and -0.01 for an even one: negative, so the control holds 0 in every month.
    # With the signal: after S = 1 the forecast is 0.01, before limits 4.9: limited to 1.5. Difference 1.5.
    # After S = 0 the forecast is -0.03: limited to 0. Difference 0.
    low = {month: 1.5 if month[1] % 2 == 0 else 0.0 for month in SAW_WEIGHTS}
    assert_hand_worked(weights_of_the_case(saw_table(odd=0.01, even=-0.03)), low)


def test_mine_own_computation_limits_each_investor_on_its_own():
    assert set(own_weights(saw_table(odd=0.03, even=-0.01)).dropna().round(12)) == {0.0, -1.5}
    assert set(own_weights(saw_table(odd=0.01, even=-0.03)).dropna().round(12)) == {1.5, 0.0}


# ---------------------------------------------------------------------------------------------------------------------
# 3. Made-up markets
# ---------------------------------------------------------------------------------------------------------------------


def generated(seed: int, first_year: int, last_year: int, **settings) -> pd.DataFrame:
    """A monthly made-up market as a table. Its months are dated on their last trading day, not their last calendar day."""
    return table_of(make_market(seed, first_year, last_year, "monthly", **settings))


def position_of(dates: pd.DatetimeIndex, year: int, month: int) -> int:
    return months_of(dates).index((year, month))


@functools.cache
def market(name: str) -> MarketData:
    if name == "from_1940":
        # A steady premium and an index that has nothing to do with it: both investors stay inside their limits.
        # The months around the fixed start stand out, and the years before it earn 3% a month more than the rest.
        table = generated(1, 1940, 1984, premium=0.0003, predictors=("gw_index",))
        mkt = table["mkt"].to_numpy().copy()
        mkt[: position_of(table.index, 1950, 11)] += 0.03
        for when, value in (((1950, 11), -0.20), ((1950, 12), 0.25), ((1951, 1), -0.15), ((1951, 2), 0.18)):
            mkt[position_of(table.index, *when)] = value
        table["mkt"] = mkt
    elif name == "trend_from_1961":
        # Long spells of rising and of falling prices, and an index built from the returns themselves: the signal
        # predicts, the forecasts are large, and both investors hit both limits. It runs on long after 2011.
        table = generated(3, 1961, 2024, effect="trend")
        table["gw_index"] = 100.0 * (1.0 + table["mkt"] + table["rf"]).cumprod()
    elif name == "null_from_1961":
        # One of the markets of the project's own check with nothing to find (seed 2, without a premium).
        table = generated(2, 1961, 2024, predictors=("gw_index",))
    elif name == "from_1968":
        # Begins after January 1961: the sixtieth month, December 1972, is the first that can have a weight.
        table = generated(7, 1968, 1992, premium=0.0003, predictors=("gw_index",))
    elif name == "index_from_mid_1963":
        # The returns begin in January 1961, the index thirty months later: its first nine months end in March 1964.
        table = generated(5, 1961, 1984, premium=0.0003, predictors=("gw_index",))
        table.loc[table.index[:30], "gw_index"] = EMPTY
    elif name == "from_june_1950":
        # Before December 1950, yet too late for a signal in that month: the first nine levels end in February 1951.
        table = generated(6, 1950, 1979, premium=0.0003, predictors=("gw_index",)).iloc[5:]
    else:
        raise KeyError(name)
    return MarketData(table[["mkt", "gw_index"]], "monthly")


MARKETS = ("from_1940", "trend_from_1961", "null_from_1961", "from_1968", "index_from_mid_1963", "from_june_1950")
# name: (first month of the control's average, first premium of the regression, first weight), by R7, R11 and R14
BEGINNINGS = {
    "from_1940": ((1950, 12), (1951, 1), (1965, 12)),
    "trend_from_1961": ((1961, 9), (1961, 10), (1965, 12)),
    "null_from_1961": ((1961, 9), (1961, 10), (1965, 12)),
    "from_1968": ((1968, 9), (1968, 10), (1972, 12)),
    "index_from_mid_1963": ((1964, 3), (1964, 4), (1965, 12)),
    "from_june_1950": ((1951, 2), (1951, 3), (1965, 12)),
}


@pytest.mark.parametrize("name", MARKETS)
def test_mine_the_windows_of_own_computation_begin_where_the_rules_say(name):
    steps = own_steps(market(name))
    first = tuple(months_of([steps[column].first_valid_index()])[0] for column in ("average", "pair_signal", "weight"))
    assert first == BEGINNINGS[name]
    assert steps["weight"].loc[steps["weight"].first_valid_index() :].notna().all()  # no hole once the weights begin


def test_mine_the_made_up_markets_reach_the_corners():
    def place(raw):
        return np.where(raw < 0, "below", np.where(raw > 1.5, "above", "inside"))

    def places(name):
        steps = own_steps(market(name)).dropna(subset=["weight"])
        return pd.Series(list(zip(place(steps["raw_signal"]), place(steps["raw_control"])))).value_counts()

    # from_1940: both investors inside their limits in at least 200 months, so that a small mistake shows in the weight.
    assert places("from_1940").get(("inside", "inside"), 0) >= 200
    # trend_from_1961: each investor below, inside and above, in every one of the nine pairings.
    trend = places("trend_from_1961")
    assert len(trend) == 9
    assert all(trend.get((signal, "inside"), 0) >= 50 for signal in ("below", "inside", "above"))
    assert all(trend.get(("inside", control), 0) >= 1 for control in ("below", "inside", "above"))
    # Both values of the signal occur often after 1965 in every market, and two markets run on to 2024 (A4).
    for name in MARKETS:
        signal = own_steps(market(name)).dropna(subset=["weight"])["signal"]
        assert min((signal == 0).sum(), (signal == 1).sum()) >= 50
    assert market("trend_from_1961").calendar[-1].year == 2024 and market("null_from_1961").calendar[-1].year == 2024
    # from_1940 is dated on trading days: its December 1950 is not the 31st.
    calendar = market("from_1940").calendar
    assert calendar[position_of(calendar, 1950, 12)].day != 31


@pytest.mark.parametrize("name", ("from_1940", "trend_from_1961"))
def test_mine_R8_the_mean_of_the_alike_months_is_the_least_squares_forecast(name):
    # R8 turns the regression of R7 into two means. Here the regression itself is run, in every twelfth month.
    data = market(name)
    steps, mkt = own_steps(data), data.series("mkt").to_numpy()
    checked = 0
    for t in np.flatnonzero(steps["weight"].notna().to_numpy())[::12]:
        window = np.flatnonzero(steps["pair_signal"].notna().to_numpy()[: t + 1])
        before, premium = steps["pair_signal"].to_numpy()[window], mkt[window]
        assert 0 < before.sum() < len(before)  # both values occur, so there is a slope
        slope, constant = np.polyfit(before, premium, 1)
        assert constant + slope * steps["signal"].iloc[t] == pytest.approx(steps["forecast"].iloc[t], abs=1e-10)
        checked += 1
    assert checked >= 19


@pytest.mark.parametrize("name", MARKETS)
def test_R3_to_R14_the_weights_are_those_of_own_computation_in_every_month(name):
    data = market(name)
    assert_weights(weights_of_the_case(data), own_weights(data))


@pytest.mark.parametrize("name", MARKETS)
def test_R14_no_weight_before_the_first_month_the_rules_allow(name):
    data = market(name)
    weights, first = weights_of_the_case(data), BEGINNINGS[name][2]
    assert months_of([weights.first_valid_index()])[0] == first
    assert weights.iloc[position_of(data.calendar, *first) :].notna().all()


# ---------------------------------------------------------------------------------------------------------------------
# 4. Attacks
# ---------------------------------------------------------------------------------------------------------------------

# Cuts: the month of the first weight, the month after it, and later ones. name: months after which the data is cut
CUTS = {
    "from_1940": ((1965, 12), (1966, 1), (1967, 6), (1975, 3), (1984, 11)),
    "trend_from_1961": ((1965, 12), (1966, 1), (1980, 7), (2011, 12), (2012, 1), (2024, 11)),
}
CUT_CASES = [(name, cut) for name, cuts in CUTS.items() for cut in cuts]


def upto(rows, year: int, month: int):
    """The rows of a series or of a table through this month."""
    return rows.iloc[: position_of(rows.index, year, month) + 1]


def after(rows, year: int, month: int):
    return rows.iloc[position_of(rows.index, year, month) + 1 :]


@pytest.mark.parametrize("name, cut", CUT_CASES)
def test_R2_a_weight_does_not_change_when_everything_after_its_month_is_removed(name, cut):
    data = market(name)
    whole = weights_of_the_case(data)
    cut_off = weights_of_the_case(cut_after(data, data.calendar[position_of(data.calendar, *cut)]))
    assert upto(whole, *cut).notna().any()
    assert_weights(upto(cut_off, *cut), upto(whole, *cut), UNCHANGED)
    # R5 and R9: without a level there is no signal, and without a premium no variance, so no weight either.
    assert after(cut_off, *cut).isna().all()


@pytest.mark.parametrize("name, cut", CUT_CASES)
@pytest.mark.parametrize("series", ("mkt", "gw_index"))
def test_R2_a_weight_does_not_change_when_later_values_turn_to_garbage(name, cut, series):
    data = market(name)
    whole = weights_of_the_case(data)
    spoilt = weights_of_the_case(poison_after(data, data.calendar[position_of(data.calendar, *cut)], series))
    assert_weights(upto(spoilt, *cut), upto(whole, *cut), UNCHANGED)


@pytest.mark.parametrize("name, cut", CUT_CASES)
def test_R2_a_table_that_ends_earlier_gives_the_same_weights(name, cut):
    data = market(name)
    shorter = MarketData(upto(table_of(data), *cut), "monthly")
    assert_weights(weights_of_the_case(shorter), upto(weights_of_the_case(data), *cut), UNCHANGED)
    assert_weights(weights_of_the_case(shorter), own_weights(shorter))


def changed(data: MarketData, series: str, year: int, month: int, by: float) -> MarketData:
    table = table_of(data)
    table.iloc[position_of(data.calendar, year, month), list(table.columns).index(series)] += by
    return MarketData(table, "monthly")


def test_R7_R9_R11_one_changed_premium_moves_its_own_month_and_no_earlier_one():
    # June 1972 earns 10% more. Its premium is in that month's regression, average and variance, and in no earlier one:
    # the weight dated May 1972 is the one held in June, and it may not know.
    data = market("from_1940")
    other = changed(data, "mkt", 1972, 6, 0.10)
    before, now = weights_of_the_case(data), weights_of_the_case(other)
    assert_weights(upto(now, 1972, 5), upto(before, 1972, 5), UNCHANGED)
    at = position_of(data.calendar, 1972, 6)
    assert abs(now.iloc[at] - before.iloc[at]) > 1e-3
    assert_weights(now, own_weights(other))


def test_mine_one_changed_premium_moves_the_weight_of_its_own_month():
    data = market("from_1940")
    at = position_of(data.calendar, 1972, 6)
    moved = own_weights(changed(data, "mkt", 1972, 6, 0.10)) - own_weights(data)
    assert abs(moved.iloc[at]) > 1e-3 and (moved.iloc[:at].dropna() == 0).all()


SWITCHED = (1973, 8)  # in from_1940: a month whose signal is 0, with both investors inside their limits


def test_R4_R5_one_changed_level_moves_its_own_month_and_no_earlier_one():
    # The index ends the month 10 higher, far above any nine-month mean of this market: the signal turns from 0 to 1 and
    # the forecast from the mean of one group of months to the mean of the other. No earlier weight may know.
    data = market("from_1940")
    other = changed(data, "gw_index", *SWITCHED, 10.0)
    before, now = weights_of_the_case(data), weights_of_the_case(other)
    at = position_of(data.calendar, *SWITCHED)
    assert_weights(now.iloc[:at], before.iloc[:at], UNCHANGED)
    assert abs(now.iloc[at] - before.iloc[at]) > 1e-3
    assert_weights(now, own_weights(other))


def test_mine_one_changed_level_switches_the_signal_of_its_own_month():
    data = market("from_1940")
    at = position_of(data.calendar, *SWITCHED)
    plain, other = own_steps(data), own_steps(changed(data, "gw_index", *SWITCHED, 10.0))
    assert (plain["signal"].iloc[at], other["signal"].iloc[at]) == (0.0, 1.0)
    assert 0 < plain["raw_signal"].iloc[at] < 1.5 and 0 < other["raw_signal"].iloc[at] < 1.5
    assert abs(other["weight"].iloc[at] - plain["weight"].iloc[at]) > 1e-3


def test_R5_when_the_index_ends_before_the_returns_the_weights_end_with_it():
    # The public index file can end before the returns do. The last level here is that of March 1975: its weight is
    # the last. From April 1975 there is no level, so no signal (R5) and no forecast: the weights are empty, not those
    # of a signal of 0, and not those of the last level carried on.
    data = market("from_1940")
    table = table_of(data)
    last = position_of(data.calendar, 1975, 3)
    table.iloc[last + 1 :, list(table.columns).index("gw_index")] = EMPTY
    ended = MarketData(table, "monthly")
    weights = weights_of_the_case(ended)
    assert weights.iloc[last + 1 :].isna().all()
    assert_weights(weights.iloc[: last + 1], weights_of_the_case(data).iloc[: last + 1], UNCHANGED)
    assert_weights(weights, own_weights(ended))


# ---------------------------------------------------------------------------------------------------------------------
# 5. Through the engine
# ---------------------------------------------------------------------------------------------------------------------

FIRST_HALF_OF_1966 = [(1966, month) for month in range(1, 7)]


def assert_saw_returns(run) -> None:
    """Six months of returns, January to June 1966: each is the weight dated a month earlier times the premium."""
    assert months_of(run.periods.index) == FIRST_HALF_OF_1966
    held = [SAW_WEIGHTS[month] for month in [(1965, 12)] + FIRST_HALF_OF_1966[:-1]]
    assert run.held["mkt"].tolist() == pytest.approx(held, abs=CLOSE)
    earned = [SAW_RETURNS[month] for month in FIRST_HALF_OF_1966]
    assert run.periods["judged"].tolist() == pytest.approx(earned, abs=CLOSE)
    assert run.monthly["yyyymm"].tolist() == [196601, 196602, 196603, 196604, 196605, 196606]
    assert run.monthly["ret_ls"].tolist() == pytest.approx(earned, abs=CLOSE)
    assert min(earned) > 0.01  # in this table the signal is always right


def test_mine_the_engine_turns_the_hand_worked_weights_into_the_hand_worked_returns():
    data = saw_table()
    weights = pd.Series([SAW_WEIGHTS.get(month, EMPTY) for month in months_of(data.calendar)], index=data.calendar)
    assert_saw_returns(run_weights(SPEC, weights, data.series("mkt")))


def test_R13_R15_the_whole_case_earns_the_hand_worked_returns():
    assert_saw_returns(run_market_case(CASE, saw_table()))


def test_R13_R14_the_whole_case_holds_my_weights_one_month_later_from_january_1966():
    data = market("from_1940")
    run = run_market_case(CASE, data)
    mine = own_weights(data).shift(1).dropna()  # the engine moves the weight dated t to month t+1; the code must not
    assert months_of(run.held.index[:1]) == [(1966, 1)]
    assert_weights(run.held["mkt"], mine)
    assert_weights(run.periods["judged"], mine * data.series("mkt")[mine.index])


# Added by the lead at the merge (2027-01-02), not by the breaker: while the case has no code, the tests that
# call it cannot run, and a failing file would stop the merge of every other paper. Inert once signal.py exists.
pytestmark = pytest.mark.skipif(
    not (Path(__file__).parent / "signal.py").exists(), reason="the case has no code yet"
)
