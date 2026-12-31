import numpy as np
import pandas as pd
import pytest

from pot.portfolio.longshort import HOLDING_COLUMNS, SortSettings, long_short_detail, long_short_returns

MONTHS = [200001, 200002, 200003]
STOCKS = [1, 2, 3, 4, 5, 6]
NAN = np.nan


def table(rows):
    return pd.DataFrame(rows, index=MONTHS, columns=STOCKS)


def inputs():
    signal = table([[1, 2, 3, 4, 5, 6], [6, 5, 4, 3, 2, 1], [NAN] * 6]).astype(float)
    ret = table([[NAN] * 6, [0.01, 0.03, 0.00, 0.02, 0.05, 0.03], [0.10, NAN, 0.00, 0.00, -0.02, 0.00]])
    me = table([[100, 300, 100, 100, 100, 300], [100] * 6, [100] * 6]).astype(float)
    eligible = table([[True] * 6] * 3)
    nyse = table([[True] * 6] * 3)
    return signal, ret, me, eligible, nyse


def run(settings, **overrides):
    signal, ret, me, eligible, nyse = inputs()
    frames = {"signal": signal, "ret": ret, "me": me, "eligible": eligible, "nyse": nyse}
    frames.update(overrides)
    return long_short_returns(settings=settings, **frames).set_index("yyyymm")


def test_equal_weighted_by_hand():
    out = run(SortSettings(n_quantiles=3, weighting="equal", breakpoints="all", sign=1))
    # Formed 200001: high = stocks 5, 6; low = stocks 1, 2. Returns earned in 200002.
    assert out.loc[200002, "ret_long"] == pytest.approx(0.04)
    assert out.loc[200002, "ret_short"] == pytest.approx(0.02)
    assert out.loc[200002, "ret_ls"] == pytest.approx(0.02)
    # Formed 200002: high = stocks 1, 2 (stock 2 has no return in 200003); low = stocks 5, 6.
    assert out.loc[200003, "ret_long"] == pytest.approx(0.10)
    assert out.loc[200003, "ret_short"] == pytest.approx(-0.01)
    assert out.loc[200003, "ret_ls"] == pytest.approx(0.11)
    assert out.loc[200003, "n_long"] == 2
    assert out.loc[200003, "n_long_missing"] == 1
    assert list(out.index) == [200002, 200003]


def test_value_weighted_by_hand():
    out = run(SortSettings(n_quantiles=3, weighting="value", breakpoints="all", sign=1))
    # Long: (100 * 0.05 + 300 * 0.03) / 400. Short: (100 * 0.01 + 300 * 0.03) / 400.
    assert out.loc[200002, "ret_long"] == pytest.approx(0.035)
    assert out.loc[200002, "ret_short"] == pytest.approx(0.025)
    assert out.loc[200002, "ret_ls"] == pytest.approx(0.01)


def test_negative_sign_swaps_the_legs():
    out = run(SortSettings(n_quantiles=3, weighting="equal", breakpoints="all", sign=-1))
    assert out.loc[200002, "ret_ls"] == pytest.approx(-0.02)


def test_ineligible_stock_is_left_out():
    _, _, _, eligible, _ = inputs()
    eligible.loc[200001, 6] = False
    out = run(SortSettings(n_quantiles=3, weighting="equal", breakpoints="all", sign=1), eligible=eligible)
    # Five stocks left: cut points 2.3333 and 3.6667, so high = stocks 4, 5 and low = stocks 1, 2.
    assert out.loc[200002, "ret_long"] == pytest.approx(0.035)
    assert out.loc[200002, "ret_ls"] == pytest.approx(0.015)


def test_nyse_cut_points():
    _, _, _, _, nyse = inputs()
    nyse.loc[200001] = [True, True, True, True, False, False]
    out = run(SortSettings(n_quantiles=2, weighting="equal", breakpoints="nyse", sign=1), nyse=nyse)
    # Median of NYSE signals [1, 2, 3, 4] is 2.5: low = stocks 1, 2; high = stocks 3, 4, 5, 6.
    assert out.loc[200002, "ret_long"] == pytest.approx(0.025)
    assert out.loc[200002, "ret_ls"] == pytest.approx(0.005)


def test_concentration_by_hand():
    equal = run(SortSettings(n_quantiles=3, weighting="equal", breakpoints="all", sign=1))
    # Two stocks at one half each: 1 / (0.25 + 0.25) = 2.
    for side in ("long", "short"):
        assert equal.loc[200002, f"n_eff_{side}"] == pytest.approx(2.0)
        assert equal.loc[200002, f"max_weight_{side}"] == pytest.approx(0.5)
    # In 200003 stock 2 has no return, so stock 1 is the whole long side.
    assert equal.loc[200003, "n_eff_long"] == pytest.approx(1.0)
    assert equal.loc[200003, "max_weight_long"] == pytest.approx(1.0)

    value = run(SortSettings(n_quantiles=3, weighting="value", breakpoints="all", sign=1))
    # Market values 100 and 300 give weights 0.25 and 0.75: 1 / (0.0625 + 0.5625) = 1.6.
    for side in ("long", "short"):
        assert value.loc[200002, f"n_eff_{side}"] == pytest.approx(1.6)
        assert value.loc[200002, f"max_weight_{side}"] == pytest.approx(0.75)


def test_holdings_explain_the_returns():
    signal, ret, me, eligible, nyse = inputs()
    settings = SortSettings(n_quantiles=3, weighting="value", breakpoints="all", sign=1)
    monthly, holdings = long_short_detail(signal, ret, me, eligible, nyse, settings)
    assert list(holdings.columns) == HOLDING_COLUMNS
    long = holdings[(holdings["yyyymm"] == 200002) & (holdings["side"] == "long")]
    assert list(long["permno"]) == [5, 6]
    assert list(long["weight"]) == pytest.approx([0.25, 0.75])
    for row in monthly.itertuples():
        for side, expected in (("long", row.ret_long), ("short", row.ret_short)):
            held = holdings[(holdings["yyyymm"] == row.yyyymm) & (holdings["side"] == side)]
            earned = ret.loc[row.yyyymm, held["permno"]].to_numpy()
            assert float(held["weight"].to_numpy() @ earned) == pytest.approx(expected)
