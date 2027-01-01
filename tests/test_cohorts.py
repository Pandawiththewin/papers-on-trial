"""Portfolios held for several months, and sorts by fixed thresholds: small examples by hand."""

import numpy as np
import pandas as pd
import pytest

from pot.costs.rules import load_cost_rules
from pot.costs.turnover import net_returns
from pot.portfolio.longshort import SortSettings, long_short_detail

NAN = np.nan
HALF_SPREAD = 0.002


def table(rows, months):
    return pd.DataFrame(rows, index=months, columns=range(1, len(rows[0]) + 1), dtype=float)


def run(signal, ret, me, settings, eligible=None):
    listed = ret.notna() | True if eligible is None else eligible
    return long_short_detail(signal=signal, ret=ret, me=me, eligible=listed, nyse=listed, settings=settings)


def weights(holdings, month, side):
    rows = holdings[(holdings["yyyymm"] == month) & (holdings["side"] == side)]
    assert rows["permno"].is_monotonic_increasing and rows["permno"].is_unique
    return dict(zip(rows["permno"], rows["weight"]))


def row(monthly, month):
    return monthly.set_index("yyyymm").loc[month].to_dict()


def costs(monthly, holdings, ret):
    half = pd.DataFrame(HALF_SPREAD, index=ret.index, columns=ret.columns)
    return net_returns(monthly, holdings, ret, half, load_cost_rules()).monthly.set_index("yyyymm")


# First example: formed every month, held three months, equal weights, two groups cut at the middle value.
MONTHS = [200101, 200102, 200103, 200104, 200105, 200106]
SIGNAL = table([
    [9, 8, 2, 1, NAN, NAN, NAN, NAN],  # cohort A: long 1 2, short 3 4; held February to April
    [9, NAN, 2, NAN, 8, 1, NAN, NAN],  # cohort B: long 1 5, short 3 6; held March to May
    [2, NAN, NAN, 1, NAN, NAN, 9, 8],  # cohort C: long 7 8, short 1 4; held April to June
    [NAN, 9, NAN, NAN, 2, NAN, 8, 1],  # cohort D: long 2 7, short 5 8; held May to June, where the record ends
    [NAN] * 8,  # no cohort is formed in May
    [9, 8, 2, 1, NAN, NAN, NAN, NAN],  # nothing is left to earn
], MONTHS)  # fmt: skip
RET = table([
    [0.50] * 8,  # never earned
    [0.04, 0.02, 0.01, -0.03, 0.00, 0.00, 0.00, 0.00],
    [0.02, NAN, -0.02, 0.04, 0.06, 0.00, 0.00, 0.00],  # stock 2 has no return in March, and is back in April
    [0.03, 0.05, 0.02, 0.00, -0.01, 0.04, 0.08, 0.02],
    [-0.02, 0.01, 0.03, 0.01, 0.04, NAN, 0.02, 0.00],
    [0.01, 0.03, 0.05, 0.02, NAN, 0.02, 0.06, NAN],  # the short side of cohort D has no return at all
], MONTHS)  # fmt: skip
THREE_MONTHS = SortSettings(2, "equal", "all", 1, holding_months=3)


@pytest.fixture(scope="module")
def overlapping():
    return run(SIGNAL, RET, RET * NAN, THREE_MONTHS)


def test_overlapping_cohorts_returns_by_hand(overlapping):
    monthly = overlapping[0]
    assert list(monthly["yyyymm"]) == [200102, 200103, 200104, 200105, 200106]
    # February: A (0.04 + 0.02) / 2 - (0.01 - 0.03) / 2 = 0.03 + 0.01 = 0.04
    # March:    A 0.02 (stock 1 alone) - (-0.02 + 0.04) / 2 = 0.01;  B (0.02 + 0.06) / 2 - (-0.02 + 0) / 2 = 0.05.  Mean 0.03
    # April:    A 0.04 - 0.01 = 0.03;  B 0.01 - 0.03 = -0.02;  C 0.05 - 0.015 = 0.035.  Mean 0.045 / 3 = 0.015
    # May:      B 0.01 - 0.03 (stock 3 alone) = -0.02;  C 0.01 + 0.005 = 0.015;  D 0.015 - 0.02 = -0.005.  Mean -0.01 / 3
    # June:     C 0.06 (stock 7 alone) - 0.015 = 0.045;  D has an empty short side and is left out
    assert list(monthly["ret_ls"]) == pytest.approx([0.04, 0.03, 0.015, -0.01 / 3, 0.045])
    assert list(monthly["ret_long"]) == pytest.approx([0.03, 0.03, 0.10 / 3, 0.035 / 3, 0.06])
    assert list(monthly["ret_short"]) == pytest.approx([-0.01, 0.00, 0.055 / 3, 0.015, 0.015])


def test_overlapping_cohorts_holdings_by_hand(overlapping):
    holdings = overlapping[1]
    # March: A holds stock 1 alone, B holds 1 and 5 at one half each. So 1: (1 + 1/2) / 2, and 5: (1/2) / 2.
    assert weights(holdings, 200103, "long") == pytest.approx({1: 0.75, 5: 0.25})
    assert weights(holdings, 200103, "short") == pytest.approx({3: 0.5, 4: 0.25, 6: 0.25})
    # April: every weight is a sum of halves, divided by three. Stock 1 is long in A and B and short in C.
    assert weights(holdings, 200104, "long") == pytest.approx({1: 2 / 6, 2: 1 / 6, 5: 1 / 6, 7: 1 / 6, 8: 1 / 6})
    assert weights(holdings, 200104, "short") == pytest.approx({1: 1 / 6, 3: 2 / 6, 4: 2 / 6, 6: 1 / 6})
    assert weights(holdings, 200105, "long") == pytest.approx({1: 1 / 6, 2: 1 / 6, 5: 1 / 6, 7: 2 / 6, 8: 1 / 6})
    assert weights(holdings, 200105, "short") == pytest.approx({1: 1 / 6, 3: 2 / 6, 4: 1 / 6, 5: 1 / 6, 8: 1 / 6})
    # June: only C counts. Stock 2 of cohort D has a return, but its cohort is left out.
    assert weights(holdings, 200106, "long") == pytest.approx({7: 1.0})
    assert weights(holdings, 200106, "short") == pytest.approx({1: 0.5, 4: 0.5})


def test_overlapping_cohorts_counts_by_hand(overlapping):
    monthly = overlapping[0]
    # Different stocks over all cohorts that count, and those of them that carry no weight.
    assert list(monthly["n_long"]) == [2, 3, 5, 5, 2]
    assert list(monthly["n_long_missing"]) == [0, 1, 0, 0, 1]
    assert list(monthly["n_short"]) == [2, 3, 4, 6, 2]
    assert list(monthly["n_short_missing"]) == [0, 0, 0, 1, 0]
    # March long: 1 / (0.5625 + 0.0625) = 1.6. March short: 1 / (0.25 + 2 * 0.0625) = 8 / 3.
    # April long: 36 / (4 + 4 * 1) = 4.5. April short: 36 / (1 + 4 + 4 + 1) = 3.6. May: 36 / 8 = 4.5 on both sides.
    assert list(monthly["n_eff_long"]) == pytest.approx([2, 1.6, 4.5, 4.5, 1])
    assert list(monthly["n_eff_short"]) == pytest.approx([2, 8 / 3, 3.6, 4.5, 2])
    assert list(monthly["max_weight_long"]) == pytest.approx([1 / 2, 3 / 4, 1 / 3, 1 / 3, 1])
    assert list(monthly["max_weight_short"]) == pytest.approx([1 / 2, 1 / 2, 1 / 3, 1 / 3, 1 / 2])


def test_trading_costs_of_overlapping_cohorts_by_hand(overlapping):
    out = costs(*overlapping, RET)
    # End of March, long. Stock 1 grew from 0.75 to 0.765 and stock 5 from 0.25 to 0.265.
    #   Trades: 1 to 1/3 is -0.431667, 5 to 1/6 is -0.098333, and 2, 7, 8 are bought at 1/6 each: 1.03 in all.
    # End of March, short. Stock 3 is at 0.49, stock 4 at 0.26, stock 6 at 0.25.
    #   Trades: 1 +0.166667, 3 -0.156667, 4 +0.073333, 6 -0.083333: 0.48 in all.
    assert out.loc[200104, "to_long"] == pytest.approx(0.515)
    assert out.loc[200104, "to_short"] == pytest.approx(0.24)
    assert out.loc[200104, "tc_long"] == pytest.approx(1.03 * HALF_SPREAD)
    assert out.loc[200104, "ret_net"] == pytest.approx(0.015 - 1.51 * HALF_SPREAD)


# Second example: formed at the end of January and April, held three months, weighted by market value.
SEASONS = [200101, 200102, 200103, 200104, 200105, 200106, 200107, 200108]
SEASON_SIGNAL = table([
    [9, 8, 2, 1, NAN],  # long 1 2, short 3 4; held February to April
    [1, 2, 8, 9, NAN],  # February and March are not formation months: these signals are never used
    [1, 2, 8, 9, NAN],
    [1, 2, 9, NAN, 8],  # long 3 5, short 1 2; held May to July
    [9, 8, 2, 1, NAN],
    [9, 8, 2, 1, NAN],
    [9, 8, 2, 1, NAN],
    [NAN] * 5,
], SEASONS)  # fmt: skip
SEASON_ME = table([
    [100, 300, 200, 200, 100],
    [120, 240, 250, 150, 100],
    [150, 210, 300, NAN, 100],  # stock 4 has neither a return nor a value in March
    [200, 200, 300, 160, 100],
    [NAN, 200, 100, 160, 300],  # stock 1 has a return in May but no value
    [100, 300, 0, 160, 100],  # stock 3 is worth nothing at the end of June
    [100, 300, 100, 160, 100],
    [100, 300, 100, 160, 100],
], SEASONS)  # fmt: skip
SEASON_RET = table([
    [0.50] * 5,
    [0.20, -0.20, 0.25, -0.25, 0.50],
    [0.25, -0.125, 0.20, NAN, 0.50],
    [0.12, -0.24, -0.10, 0.10, 0.50],
    [0.02, -0.04, 0.04, 0.50, 0.08],
    [0.50, 0.03, 0.08, 0.50, 0.04],
    [0.04, 0.00, 0.50, 0.50, 0.02],
    [0.50] * 5,
], SEASONS)  # fmt: skip
SEASONAL = SortSettings(2, "value", "all", 1, formation_months=(1, 4), holding_months=3)


@pytest.fixture(scope="module")
def seasonal():
    return run(SEASON_SIGNAL, SEASON_RET, SEASON_ME, SEASONAL)


def test_seasonal_formation_by_hand(seasonal):
    monthly, holdings = seasonal
    # Weights are the market values one month before the return. August belongs to no cohort and has no row.
    # February: 0.25 * 0.20 - 0.75 * 0.20 = -0.10;  short 0.5 * 0.25 - 0.5 * 0.25 = 0
    # March:    1/3 * 0.25 - 2/3 * 0.125 = 0;  short stock 3 alone 0.20
    # April:    5/12 * 0.12 - 7/12 * 0.24 = -0.09;  short -0.10: stock 4 has a return again, but no value in March
    # May:      0.75 * 0.04 + 0.25 * 0.08 = 0.05;  short 0.5 * 0.02 - 0.5 * 0.04 = -0.01
    # June:     0.25 * 0.08 + 0.75 * 0.04 = 0.05;  short stock 2 alone 0.03
    # July:     stock 5 alone 0.02;  short 0.25 * 0.04 + 0.75 * 0 = 0.01
    assert list(monthly["yyyymm"]) == SEASONS[1:7]
    assert list(monthly["ret_long"]) == pytest.approx([-0.10, 0.00, -0.09, 0.05, 0.05, 0.02])
    assert list(monthly["ret_short"]) == pytest.approx([0.00, 0.20, -0.10, -0.01, 0.03, 0.01])
    assert list(monthly["ret_ls"]) == pytest.approx([-0.10, -0.20, 0.01, 0.06, 0.02, 0.01])
    assert weights(holdings, 200102, "long") == pytest.approx({1: 0.25, 2: 0.75})
    assert weights(holdings, 200103, "long") == pytest.approx({1: 1 / 3, 2: 2 / 3})
    assert weights(holdings, 200103, "short") == weights(holdings, 200104, "short") == pytest.approx({3: 1.0})
    assert weights(holdings, 200104, "long") == pytest.approx({1: 5 / 12, 2: 7 / 12})
    assert weights(holdings, 200106, "short") == pytest.approx({2: 1.0})
    assert weights(holdings, 200107, "long") == pytest.approx({5: 1.0})
    assert list(monthly["n_long"]) == list(monthly["n_short"]) == [2] * 6
    assert list(monthly["n_long_missing"]) == [0, 0, 0, 0, 0, 1]
    assert list(monthly["n_short_missing"]) == [0, 1, 1, 0, 1, 0]


def test_a_cohort_carried_forward_trades_only_to_restore_its_weights(seasonal):
    out = costs(*seasonal, SEASON_RET)
    # End of February, long. One dollar became 0.30 + 0.60 = 0.90, already in the ratio 1 to 2 of the new weights.
    #   Trades: 0.0333 + 0.0667 = 0.10, only to be back at one dollar. Turnover 0.05.
    # End of February, short. 3 is at 0.625 and 4 at 0.375. Stock 4 leaves and stock 3 goes to 1. Turnover 0.375.
    assert out.loc[200103, "to_long"] == pytest.approx(0.05)
    assert out.loc[200103, "to_short"] == pytest.approx(0.375)
    # End of March, short: stock 3 went from 1 to 1.20 and is still alone. Turnover 0.10.
    assert out.loc[200104, "to_short"] == pytest.approx(0.10)


def test_membership_is_judged_in_the_formation_month_only():
    eligible = SEASON_RET.notna() | True
    eligible.loc[[200102, 200103]] = False
    monthly, _ = run(SEASON_SIGNAL, SEASON_RET, SEASON_ME, SEASONAL, eligible)
    assert list(monthly["ret_ls"]) == pytest.approx([-0.10, -0.20, 0.01, 0.06, 0.02, 0.01])
    eligible.loc[200101, 1] = False
    monthly, holdings = run(SEASON_SIGNAL, SEASON_RET, SEASON_ME, SEASONAL, eligible)
    # Without stock 1 the middle value is 2: stock 2 is long and stocks 3 and 4 are short, for all three months.
    for month in (200102, 200103, 200104):
        assert weights(holdings, month, "long") == pytest.approx({2: 1.0})


def test_a_side_in_which_every_stock_is_worth_nothing_is_empty():
    size = SEASON_ME.copy()
    size.loc[200106, [3, 5]] = 0.0  # the whole long side of July
    monthly, holdings = run(SEASON_SIGNAL, SEASON_RET, size, SEASONAL)
    assert list(monthly["yyyymm"]) == SEASONS[1:6]
    assert set(holdings["yyyymm"]) == set(SEASONS[1:6])


def test_the_smallest_side_counts_the_combined_holdings():
    wide = SortSettings(2, "equal", "all", 1, min_stocks=3, holding_months=3)
    # Combined sides hold 2 and 2, 2 and 3, 5 and 4, 5 and 5, 1 and 2 stocks.
    assert list(run(SIGNAL, RET, RET * NAN, wide)[0]["yyyymm"]) == [200104, 200105]


def test_a_negative_sign_swaps_the_sides_of_every_cohort(overlapping):
    swapped = run(SIGNAL, RET, RET * NAN, SortSettings(2, "equal", "all", -1, holding_months=3))[0]
    assert list(swapped["ret_ls"]) == pytest.approx([-value for value in overlapping[0]["ret_ls"]])


# Thresholds: scores from 0 to 9.
SCORES = table([[9, 8, 7.9, 1.1, 1, 0, NAN], [9, 7, 7, 1, 0, 0, NAN], [7, 7, 7, 1, 1, 1, 1]], MONTHS[:3])
SCORE_RET = table([[NAN] * 7, [0.04, 0.02, 0.5, 0.5, 0.03, -0.01, 0.5], [0.05, 0.5, 0.5, 0.01, 0.02, 0.03, 0.5]], MONTHS[:3])


def by_thresholds(long, short):
    return SortSettings(None, "equal", None, 1, sort="thresholds", long_cut=long, short_cut=short)


def test_thresholds_by_hand():
    monthly, holdings = run(SCORES, SCORE_RET, SCORE_RET, by_thresholds(("at_least", 8.0), ("at_most", 1.0)))
    # Formed in January: 9 and 8 are long, 1 and 0 are short. 0.03 - 0.01 = 0.02.
    # Formed in February: 9 is long; 1, 0 and 0 are short. 0.05 - 0.02 = 0.03.
    assert list(monthly["ret_ls"]) == pytest.approx([0.02, 0.03])
    assert weights(holdings, 200102, "long") == pytest.approx({1: 0.5, 2: 0.5})
    assert weights(holdings, 200102, "short") == pytest.approx({5: 0.5, 6: 0.5})
    assert weights(holdings, 200103, "short") == pytest.approx({4: 1 / 3, 5: 1 / 3, 6: 1 / 3})


def test_low_scores_can_be_the_long_side():
    monthly, _ = run(SCORES, SCORE_RET, SCORE_RET, by_thresholds(("at_most", 1.0), ("at_least", 8.0)))
    assert list(monthly["ret_ls"]) == pytest.approx([-0.02, -0.03])


def test_a_month_in_which_no_score_is_high_enough_has_no_portfolio():
    monthly, _ = run(SCORES, SCORE_RET, SCORE_RET, by_thresholds(("at_least", 9.0), ("at_most", 0.5)))
    assert list(monthly["yyyymm"]) == [200102, 200103]
    monthly, holdings = run(SCORES, SCORE_RET, SCORE_RET, by_thresholds(("at_least", 9.5), ("at_most", 1.0)))
    assert monthly.empty and holdings.empty


def test_thresholds_leave_out_stocks_outside_the_universe():
    eligible = SCORES.notna() | True
    eligible.loc[200101, [2, 6]] = False
    _, holdings = run(SCORES, SCORE_RET, SCORE_RET, by_thresholds(("at_least", 8.0), ("at_most", 1.0)), eligible)
    assert weights(holdings, 200102, "long") == pytest.approx({1: 1.0})
    assert weights(holdings, 200102, "short") == pytest.approx({5: 1.0})
