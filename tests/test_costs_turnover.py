import numpy as np
import pandas as pd
import pytest

from pot.costs.rules import load_cost_rules
from pot.costs.turnover import MONTHLY_COLUMNS, cost_summary, net_returns

RULES = load_cost_rules()
NAN = np.nan
MONTHS = [200101, 200102, 200103]
STOCKS = [1, 2, 3, 4, 5, 6]


def table(rows, months=MONTHS, stocks=STOCKS):
    return pd.DataFrame(rows, index=months, columns=stocks)


def holdings(*sides):
    """Each side is (month, "long" or "short", {stock: weight})."""
    rows = [(month, side, permno, weight) for month, side, held in sides for permno, weight in held.items()]
    return pd.DataFrame(rows, columns=["yyyymm", "side", "permno", "weight"])


def gross(values, months=MONTHS):
    return pd.DataFrame({"yyyymm": months, "ret_ls": values})


# Long side: stock 1 stays, stock 2 leaves after 200101, stock 3 enters in 200102 and delists in that month.
# Short side: stock 4 stays, stock 5 leaves, stock 6 enters and delists. The same months.
PRICE_RET = table([
    [0.10, -0.20, NAN, -0.10, 0.20, NAN],
    [0.04, NAN, -0.30, 0.02, NAN, -0.60],
    [0.00, NAN, NAN, 0.00, NAN, NAN],
])
HALF = table([
    [0.002, 0.004, 0.010, 0.001, 0.005, 0.008],
    [0.003, NAN, NAN, 0.002, NAN, NAN],  # stocks 3 and 6 delist, so no exit trade needs a spread
    [NAN] * 6,  # nothing is traded after the last month
])
CASH = table([[False] * 6, [False, False, True, False, False, True], [False] * 6])
GROSS = gross([0.03, 0.02, -0.01])
EQUAL = holdings(
    (200101, "long", {1: 0.5, 2: 0.5}), (200101, "short", {4: 0.5, 5: 0.5}),
    (200102, "long", {1: 0.5, 3: 0.5}), (200102, "short", {4: 0.5, 6: 0.5}),
    (200103, "long", {1: 1.0}), (200103, "short", {4: 1.0}),
)
VALUE = holdings(
    (200101, "long", {1: 0.75, 2: 0.25}), (200101, "short", {4: 0.80, 5: 0.20}),
    (200102, "long", {1: 0.60, 3: 0.40}), (200102, "short", {4: 0.90, 6: 0.10}),
    (200103, "long", {1: 1.0}), (200103, "short", {4: 1.0}),
)


def run(held=EQUAL, monthly=GROSS, price_ret=PRICE_RET, half_spread=HALF, ends_as_cash=CASH, **kwargs):
    return net_returns(monthly, held, price_ret, half_spread, RULES, ends_as_cash=ends_as_cash, **kwargs)


def close(value):
    return pytest.approx(value, abs=1e-15)


def test_equal_weighted_by_hand():
    out = run().monthly
    assert list(out.columns) == MONTHLY_COLUMNS
    out = out.set_index("yyyymm")
    # Long, end of 200101: drifted 1: 0.5 * 1.10 = 0.55, 2: 0.5 * 0.80 = 0.40.
    # Trades 1: -0.05, 2: -0.40, 3: +0.50. Turnover 0.95 / 2. Cost 0.05 * 0.002 + 0.40 * 0.004 + 0.50 * 0.010.
    assert out.loc[200102, "to_long"] == close(0.475)
    assert out.loc[200102, "tc_long"] == close(0.0067)
    # Short: drifted 4: 0.45, 5: 0.60. Trades +0.05, -0.60, +0.50. Cost 0.00005 + 0.0030 + 0.0040.
    assert out.loc[200102, "to_short"] == close(0.575)
    assert out.loc[200102, "tc_short"] == close(0.00705)
    assert out.loc[200102, "ret_net"] == close(0.00625)
    # Long, end of 200102: stock 3 turned into cash. Stock 1 goes from 0.52 to 1: buy 0.48 at 0.003.
    assert out.loc[200103, "to_long"] == close(0.24)
    assert out.loc[200103, "tc_long"] == close(0.00144)
    # Short: stock 4 goes from 0.51 to 1: 0.49 at 0.002.
    assert out.loc[200103, "to_short"] == close(0.245)
    assert out.loc[200103, "tc_short"] == close(0.00098)
    assert out.loc[200103, "ret_net"] == close(-0.01242)


def test_value_weighted_by_hand():
    out = run(VALUE).monthly.set_index("yyyymm")
    # Long, end of 200101: drifted 0.825 and 0.20. Trades 1: -0.225, 2: -0.20, 3: +0.40.
    assert out.loc[200102, "to_long"] == close(0.4125)
    assert out.loc[200102, "tc_long"] == close(0.00525)  # 0.00045 + 0.0008 + 0.0040
    # Short: drifted 0.72 and 0.24. Trades 4: +0.18, 5: -0.24, 6: +0.10.
    assert out.loc[200102, "to_short"] == close(0.26)
    assert out.loc[200102, "tc_short"] == close(0.00218)  # 0.00018 + 0.0012 + 0.0008
    assert out.loc[200102, "ret_net"] == close(0.01257)
    # End of 200102: long 0.60 * 1.04 = 0.624 to 1; short 0.90 * 1.02 = 0.918 to 1.
    assert out.loc[200103, "to_long"] == close(0.188)
    assert out.loc[200103, "tc_long"] == close(0.001128)
    assert out.loc[200103, "to_short"] == close(0.041)
    assert out.loc[200103, "tc_short"] == close(0.000164)
    assert out.loc[200103, "ret_net"] == close(-0.011292)


def test_first_month_is_flagged_and_free():
    out = run().monthly
    assert list(out["built_from_cash"]) == [True, False, False]
    assert list(out.loc[0, ["to_long", "to_short", "tc_long", "tc_short"]]) == [0.0] * 4
    assert out.loc[0, "ret_net"] == 0.03


def test_an_ordinary_exit_is_charged_where_a_delisting_is_not():
    half = HALF.copy()
    half.loc[200102, [3, 6]] = 0.01
    out = run(half_spread=half, ends_as_cash=None).monthly.set_index("yyyymm")
    # Stock 3 is now sold: 0.5 * 0.70 = 0.35 at 0.010. Stock 6: 0.5 * 0.40 = 0.20 at 0.010.
    assert out.loc[200103, "to_long"] == close(0.24 + 0.175)
    assert out.loc[200103, "tc_long"] == close(0.00144 + 0.0035)
    assert out.loc[200103, "to_short"] == close(0.245 + 0.10)
    assert out.loc[200103, "tc_short"] == close(0.00098 + 0.0020)


def test_a_delisted_stock_that_is_held_again_is_bought_in_full():
    cash = CASH.copy()
    cash.loc[200101, 1] = True
    out = run(ends_as_cash=cash).monthly.set_index("yyyymm")
    # Stock 1 is bought for 0.50 instead of being trimmed by 0.05.
    assert out.loc[200102, "to_long"] == close((0.50 + 0.40 + 0.50) / 2)


def test_skipped_month_sells_everything_and_buys_it_back():
    months = [200101, 200102, 200103, 200104]
    held = holdings(
        (200101, "long", {1: 0.5, 2: 0.5}), (200101, "short", {4: 1.0}),
        (200104, "long", {1: 1.0}), (200104, "short", {4: 1.0}),
    )
    price_ret = table([[0.10, -0.20, 0, -0.10, 0, 0], [0.5] * 6, [0.5] * 6, [0.0] * 6], months)
    half = table([[0.002, 0.004, NAN, 0.001, NAN, NAN], [NAN] * 6, [0.003, NAN, NAN, 0.006, NAN, NAN], [NAN] * 6], months)
    out = run(held, gross([0.03, 0.02], [200101, 200104]), price_ret, half, None).monthly.set_index("yyyymm")
    # Long: sell 0.55 at 0.002 and 0.40 at 0.004 (200101), buy 1.0 at 0.003 (200103).
    assert out.loc[200104, "to_long"] == close(0.975)
    assert out.loc[200104, "tc_long"] == close(0.0011 + 0.0016 + 0.0030)
    # Short: close 0.90 at 0.001, open 1.0 at 0.006.
    assert out.loc[200104, "to_short"] == close(0.95)
    assert out.loc[200104, "tc_short"] == close(0.0009 + 0.0060)
    assert out.loc[200104, "ret_net"] == close(0.02 - 0.0057 - 0.0069)
    assert not out.loc[200104, "built_from_cash"]


def test_december_and_january_are_neighbours():
    months = [200012, 200101]
    held = holdings(*[(m, side, {s: 1.0}) for m in months for side, s in (("long", 1), ("short", 4))])
    zero = table([[0.0] * 6] * 2, months)
    out = run(held, gross([0.0, 0.0], months), zero, zero + 0.01, None).monthly
    assert out.loc[1, "to_long"] == 0.0


def test_missing_half_spread_names_the_count_only():
    half = HALF.copy()
    half.loc[200101, [2, 6]] = NAN
    half.loc[200102, 1] = NAN
    with pytest.raises(ValueError, match="^3 traded stock-months have no half-spread$"):
        run(half_spread=half)
    with pytest.raises(ValueError, match="^2 traded stock-months have no half-spread$"):
        run(half_spread=HALF.drop(columns=[4]))


def test_full_spreads_in_percent_are_refused():
    with pytest.raises(ValueError, match="half_spread has 5 values outside"):
        run(half_spread=HALF * 100)


@pytest.mark.parametrize("scale", [0.5, 2.0])
def test_scale_multiplies_costs_and_not_turnover(scale):
    base, scaled = run().monthly, run(scale=scale).monthly
    for name in ("tc_long", "tc_short"):
        assert list(scaled[name]) == pytest.approx(list(base[name] * scale), abs=1e-15)
    assert list(scaled["to_long"]) == list(base["to_long"])
    assert scaled.loc[1, "ret_net"] == close(0.02 - scale * 0.01375)


def test_missing_price_return_drifts_with_zero_and_is_counted():
    price_ret = PRICE_RET.copy()
    price_ret.loc[200101, 1] = NAN
    result = run(price_ret=price_ret)
    # Stock 1 stays at 0.50, so only 2 and 3 trade: 0.40 + 0.50.
    assert result.monthly.loc[1, "to_long"] == close(0.45)
    assert result.n_missing_price_ret == 1
    assert run().n_missing_price_ret == 0


def test_trades_explain_the_costs():
    result = run()
    trades = result.trades
    first = trades[(trades["yyyymm"] == 200102) & (trades["side"] == "long")].set_index("permno")
    assert list(first["trade_month"].unique()) == [200101]
    assert first["trade"].to_dict() == pytest.approx({1: -0.05, 2: -0.40, 3: 0.50})
    total = trades.groupby("yyyymm")["cost"].sum()
    charged = result.monthly.set_index("yyyymm").loc[total.index]
    assert list(total) == pytest.approx(list(charged["tc_long"] + charged["tc_short"]))


def test_summary_by_hand():
    summary = cost_summary(run().monthly)
    assert summary["avg_turnover_long"] == close(0.3575)  # (0.475 + 0.24) / 2, the free first month left out
    assert summary["avg_turnover_short"] == close(0.41)  # (0.575 + 0.245) / 2
    assert summary["avg_monthly_cost"] == close(0.008085)  # (0.01375 + 0.00242) / 2
    assert summary["avg_spread_paid"] == close(0.01617 / 1.535)
    assert summary["n_months"] == 2


def test_summary_without_any_charged_month():
    first = EQUAL[EQUAL["yyyymm"] == 200101]
    summary = cost_summary(run(first, GROSS.iloc[:1]).monthly)
    assert summary["n_months"] == 0
    assert np.isnan(summary["avg_spread_paid"])


def test_no_holding_month_gives_an_empty_table():
    result = run(EQUAL.iloc[:0], GROSS.iloc[:0])
    assert list(result.monthly.columns) == MONTHLY_COLUMNS
    assert len(result.monthly) == 0 and len(result.trades) == 0


def test_holdings_and_returns_must_cover_the_same_months():
    with pytest.raises(ValueError, match="1 months"):
        run(monthly=GROSS.iloc[:2])
    with pytest.raises(ValueError, match="1 months"):
        run(EQUAL[~((EQUAL["yyyymm"] == 200103) & (EQUAL["side"] == "short"))])


def test_weights_must_add_up_to_one():
    held = EQUAL.copy()
    held.loc[0, "weight"] = 0.6
    with pytest.raises(ValueError, match="1 side-months"):
        run(held)


def test_duplicate_holdings_are_refused():
    with pytest.raises(ValueError, match="1 duplicate"):
        run(pd.concat([EQUAL, EQUAL.iloc[:1]]))


def test_price_returns_must_cover_the_holdings():
    with pytest.raises(ValueError, match="price_ret has no column for 1 held stocks"):
        run(price_ret=PRICE_RET.drop(columns=[2]))
    with pytest.raises(ValueError, match="price_ret has no row for 1 holding months"):
        run(price_ret=PRICE_RET.drop(index=[200101]))


def random_portfolio(seed):
    rng = np.random.default_rng(seed)
    months = [200101 + k for k in range(12)]
    stocks = list(range(1, 31))
    sides = []
    for month in months:
        chosen = rng.permutation(stocks)[:20]
        for side, group in (("long", chosen[:10]), ("short", chosen[10:])):
            weights = rng.random(10)
            sides.append((month, side, dict(zip(group.tolist(), weights / weights.sum()))))
    price_ret = table(rng.normal(0, 0.1, (12, 30)), months, stocks)
    return holdings(*sides), gross(rng.normal(0, 0.05, 12), months), price_ret


@pytest.mark.parametrize("seed", range(5))
def test_zero_spreads_leave_the_return_alone(seed):
    held, monthly, price_ret = random_portfolio(seed)
    out = run(held, monthly, price_ret, price_ret * 0.0, None).monthly
    assert list(out["ret_net"]) == list(out["ret_ls"])
    assert (out["to_long"].iloc[1:] > 0).all()


@pytest.mark.parametrize("seed", range(5))
def test_one_spread_for_all_is_what_the_summary_reports(seed):
    held, monthly, price_ret = random_portfolio(seed)
    out = run(held, monthly, price_ret, price_ret * 0.0 + 0.004, None).monthly
    assert cost_summary(out)["avg_spread_paid"] == pytest.approx(0.008)


def test_an_unchanged_equal_weighted_portfolio_has_no_turnover():
    held = holdings(*[
        (month, side, {stock: 1 / 3 for stock in group})
        for month in MONTHS for side, group in (("long", (1, 2, 3)), ("short", (4, 5, 6)))
    ])
    out = run(held, price_ret=table([[0.0] * 6] * 3), half_spread=table([[NAN] * 6] * 3), ends_as_cash=None).monthly
    assert list(out["to_long"]) == list(out["to_short"]) == [0.0] * 3
    assert list(out["ret_net"]) == list(out["ret_ls"])
