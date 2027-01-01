"""Each rule of spec.yaml on a small table built by hand. R1 to R14 and A1 to A11 are the ids in that file.

Two kinds of test: the signal alone (case_signal), and the rules that the engine carries out from the
fields of the spec (run_case_detail, which reads this case's own spec.yaml).
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pot.trial.runner import case_signal, run_case_detail

CASE = Path(__file__).parent
NAN = float("nan")


def row(permno, yyyymm, mthret, **other):
    """One stock in one month: an ordinary US share on the NYSE, unless other says otherwise."""
    plain = {
        "permno": permno, "yyyymm": yyyymm, "mthret": mthret, "mthretx": mthret, "mthprc": 20.0, "shrout": 1000.0,
        "mthvol": 5000.0, "siccd": 3000, "primaryexch": "N", "sharetype": "NS", "securitytype": "EQTY",
        "securitysubtype": "COM", "usincflg": "Y", "issuertype": "CORP", "conditionaltype": "RW",
        "tradingstatusflg": "A", "mthdelflg": "N",
    }  # fmt: skip
    return plain | other


def signal_of(*rows):
    return case_signal(CASE, pd.DataFrame(rows))


def same(series, expected):
    """Exactly these values by month, with nan where there is no signal."""
    assert list(series.index) == list(expected)
    np.testing.assert_array_equal(series.to_numpy(), np.array(list(expected.values()), dtype=float))


def twenty(yyyymm, returns=None, **other):
    """Stocks 10001 to 10020 in one month. Without returns, stock 10001 earns 1 percent, 10002 earns 2, and so on."""
    returns = [k / 100 for k in range(1, 21)] if returns is None else returns
    return [row(10000 + k, yyyymm, value, **other) for k, value in enumerate(returns, start=1)]


def held(run, yyyymm, side):
    """{stock: weight} of one side in one month."""
    part = run.holdings[(run.holdings["yyyymm"] == yyyymm) & (run.holdings["side"] == side)]
    return dict(zip(part["permno"], part["weight"]))


# The signal


def test_R1_R3_the_signal_is_the_return_with_dividends_and_not_the_price_change():
    # mthret 0.05 is a price change of 0.03 and a dividend of 0.02
    table = signal_of(row(10001, 197001, 0.05, mthretx=0.03))
    same(table[10001], {197001: 0.05})


def test_R3_nothing_is_subtracted_rounded_or_ranked():
    # The mean of the two stocks is 0.055. A market-adjusted return would be -0.0426544 and 0.0426544.
    table = signal_of(row(10001, 197001, 0.0123456), row(10002, 197001, 0.0976544))
    same(table[10001], {197001: 0.0123456})
    same(table[10002], {197001: 0.0976544})


def test_R3_zero_and_a_total_loss_are_returns_like_any_other():
    table = signal_of(row(10001, 197001, 0.0), row(10002, 197001, -1.0))
    same(table[10001], {197001: 0.0})
    same(table[10002], {197001: -1.0})


def test_R4_R5_the_row_of_a_month_holds_that_month_alone_with_no_shift():
    # Joined with the month before, February would be 1.10 x 0.80 - 1 = -0.12. Shifted, it would be 0.10.
    table = signal_of(row(10001, 197001, 0.10), row(10001, 197002, -0.20), row(10001, 197003, 0.30))
    same(table[10001], {197001: 0.10, 197002: -0.20, 197003: 0.30})


def test_R6_the_first_month_of_a_stock_has_a_signal():
    # Stock 10002 begins in February. It needs no earlier month.
    table = signal_of(row(10001, 197001, 0.01), row(10001, 197002, 0.02), row(10002, 197002, 0.07))
    same(table[10002], {197001: NAN, 197002: 0.07})


def test_R6_a_month_without_a_return_has_no_signal_and_the_next_month_has_one():
    # Stock 10001 has a February row with an empty return. Stock 10002 has no February row at all.
    table = signal_of(
        row(10001, 197001, 0.01), row(10001, 197002, NAN), row(10001, 197003, 0.03),
        row(10002, 197001, 0.04), row(10002, 197003, 0.06),
    )  # fmt: skip
    same(table[10001], {197001: 0.01, 197002: NAN, 197003: 0.03})
    same(table[10002], {197001: 0.04, 197002: NAN, 197003: 0.06})


def test_R6_a_month_in_which_no_stock_has_a_row_is_an_empty_row():
    table = signal_of(row(10001, 197001, 0.01), row(10001, 197003, 0.03))
    same(table[10001], {197001: 0.01, 197002: NAN, 197003: 0.03})


def test_R6_A10_no_price_no_size_and_no_trade_on_the_last_day_still_have_a_signal():
    # A minus sign marks a price that is the middle of bid and ask.
    table = signal_of(
        row(10001, 197001, 0.01, mthprc=NAN), row(10002, 197001, 0.02, shrout=NAN), row(10003, 197001, 0.03, mthprc=-8.5)
    )
    assert table.loc[197001].tolist() == [0.01, 0.02, 0.03]


def test_R6_the_month_a_stock_leaves_the_market_has_a_signal():
    table = signal_of(row(10001, 197001, 0.01), row(10001, 197002, -0.60, mthdelflg="Y"))
    same(table[10001], {197001: 0.01, 197002: -0.60})


def test_R2_R6_the_signal_code_blanks_no_stock_for_what_it_is():
    # A NASDAQ stock, a foreign company, a bank and a stock at 10 cents.
    table = signal_of(
        row(10001, 197001, 0.01, primaryexch="Q"), row(10002, 197001, 0.02, usincflg="N"),
        row(10003, 197001, 0.03, siccd=6020), row(10004, 197001, 0.04, mthprc=0.10),
    )  # fmt: skip
    assert table.loc[197001].tolist() == [0.01, 0.02, 0.03, 0.04]


def test_R13_the_signal_is_not_blanked_outside_the_years_of_the_paper():
    table = signal_of(row(10001, 192601, 0.01), row(10001, 193312, 0.02), row(10001, 198712, 0.03), row(10001, 202001, 0.04))
    assert table.loc[[192601, 193312, 198712, 202001], 10001].tolist() == [0.01, 0.02, 0.03, 0.04]


# The rules that the engine carries out from the fields of the spec


def test_R2_A1_A2_universe_keeps_banks_and_cheap_stocks_and_leaves_out_nasdaq_and_foreign_companies():
    # The 20 plain stocks earn 1 to 20 percent in January. Four more stocks fall further than all of them.
    # Two may be ranked: a bank (-50 percent) and an AMEX stock at 10 cents (-40 percent).
    # Two may not: a NASDAQ stock (-60 percent) and a foreign company (-70 percent).
    # 22 stocks are ranked. The lowest cut lies 0.1 x 21 = 2.1 steps above the lowest stock: three stocks are at or
    # below it, the bank, the cheap one and 10001.
    odd = {
        20001: (-0.50, {"siccd": 6020}), 20002: (-0.40, {"primaryexch": "A", "mthprc": 0.10}),
        20003: (-0.60, {"primaryexch": "Q"}), 20004: (-0.70, {"usincflg": "N"}),
    }  # fmt: skip
    january = twenty(197001) + [row(permno, 197001, value, **other) for permno, (value, other) in odd.items()]
    february = twenty(197002) + [row(permno, 197002, 0.0, **other) for permno, (_, other) in odd.items()]
    run = run_case_detail(CASE, pd.DataFrame(january + february))
    assert set(held(run, 197002, "long")) == {10001, 20001, 20002}


def test_R7_R8_R9_R12_the_lowest_tenth_is_bought_and_the_highest_tenth_sold_in_equal_weights():
    # January returns are 1 to 20 percent, so a tenth is two stocks: P1 is 10001 and 10002, P10 is 10019 and 10020.
    # February: P1 earns (0.10 + 0.30) / 2 = 0.20, P10 earns (0.01 + 0.05) / 2 = 0.03, the strategy 0.17.
    # One stock of each side is a hundred times larger than the other, which must not matter.
    february = [0.10, 0.30] + [0.0] * 16 + [0.01, 0.05]
    panel = pd.DataFrame(twenty(197001) + twenty(197002, february))
    panel.loc[panel["permno"].isin([10001, 10020]), "shrout"] = 100_000.0
    run = run_case_detail(CASE, panel)
    assert held(run, 197002, "long") == {10001: 0.5, 10002: 0.5}
    assert held(run, 197002, "short") == {10019: 0.5, 10020: 0.5}
    month = run.monthly.set_index("yyyymm").loc[197002]
    assert month["ret_long"] == pytest.approx(0.20)
    assert month["ret_short"] == pytest.approx(0.03)
    assert month["ret_ls"] == pytest.approx(0.17)


def test_R8_A5_the_cut_points_come_from_all_ranked_stocks_and_not_from_the_nyse_alone():
    # The ten lowest stocks are on the AMEX, the ten highest on the NYSE. Over all 20, P1 is the two lowest.
    # NYSE stocks alone earn 11 to 20 percent, which would put the lowest cut at 11.9 percent and eleven stocks in P1.
    panel = pd.DataFrame(twenty(197001) + twenty(197002))
    panel.loc[panel["permno"] <= 10010, "primaryexch"] = "A"
    assert set(held(run_case_detail(CASE, panel), 197002, "long")) == {10001, 10002}


def test_R8_A5_tied_stocks_at_a_cut_point_go_to_the_lower_group_together():
    # Three stocks fall 10 percent and the other 17 rise. The lowest cut lies 1.9 steps above the lowest stock,
    # between the second and the third, so it is -10 percent: all three are at the cut and go to P1.
    january = [-0.10] * 3 + [k / 100 for k in range(4, 21)]
    run = run_case_detail(CASE, pd.DataFrame(twenty(197001, january) + twenty(197002)))
    assert set(held(run, 197002, "long")) == {10001, 10002, 10003}


def test_R5_R10_R11_portfolios_are_formed_anew_each_month_and_held_for_the_next_month_only():
    # January ranks 10001 lowest and 10020 highest. February turns the order around. March is flat.
    upwards = [k / 100 for k in range(1, 21)]
    run = run_case_detail(CASE, pd.DataFrame(twenty(197001, upwards) + twenty(197002, upwards[::-1]) + twenty(197003, [0.0] * 20)))
    assert set(held(run, 197002, "long")) == {10001, 10002}
    assert set(held(run, 197003, "long")) == {10019, 10020}
    assert set(held(run, 197003, "short")) == {10001, 10002}
    assert list(run.monthly["yyyymm"]) == [197002, 197003]


def test_R11_A6_a_ranked_stock_without_a_return_next_month_is_left_out_of_the_average():
    # P1 is 10001 and 10002. 10001 has an empty return in February, so P1 earns the 0.30 of 10002 alone.
    # Counting the gap as zero would give 0.15. Leaving 10001 out before the ranking would bring in other stocks.
    february = [NAN, 0.30] + [0.0] * 18
    run = run_case_detail(CASE, pd.DataFrame(twenty(197001) + twenty(197002, february)))
    month = run.monthly.set_index("yyyymm").loc[197002]
    assert held(run, 197002, "long") == {10002: 1.0}
    assert month["ret_long"] == pytest.approx(0.30)
    assert (month["n_long"], month["n_long_missing"]) == (2, 1)


def test_R13_A7_returns_of_december_1933_decide_what_is_held_in_january_1934():
    run = run_case_detail(CASE, pd.DataFrame(twenty(193312) + twenty(193401)))
    assert list(run.monthly["yyyymm"]) == [193401]
    assert (run.spec.sample_start_year, run.spec.sample_end_year) == (1934, 1987)


def test_R14_the_engine_reports_plain_returns_and_no_abnormal_return():
    # Every stock earns 2 percent in February, so each side earns a plain 0.02. A return in excess of an
    # equal-weighted market would be zero.
    run = run_case_detail(CASE, pd.DataFrame(twenty(197001) + twenty(197002, [0.02] * 20)))
    month = run.monthly.set_index("yyyymm").loc[197002]
    assert month["ret_long"] == pytest.approx(0.02)
    assert month["ret_short"] == pytest.approx(0.02)
