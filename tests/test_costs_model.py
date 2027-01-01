import numpy as np
import pandas as pd
import pytest

from pot.costs.model import card_phrases, half_spreads, stocks_that_may_trade
from pot.costs.quotes import monthly_quoted_spread
from pot.costs.rules import load_cost_rules
from pot.costs.turnover import cost_summary, net_returns
from pot.data.universe import universe_ff
from pot.data.view import PanelView
from pot.synth.daily import make_daily_quotes
from pot.synth.world import make_world
from pot.trial.runner import case_portfolio, case_signal
from pot.trial.spec import load_spec

RULES = load_cost_rules()
NAN = np.nan
MONTHS = [200104, 200105]  # the last proxy month and the first quote month
STOCKS = [1, 2, 3, 4]
TOY = "cases/toy_momentum"


def table(rows, dtype=float, months=MONTHS):
    return pd.DataFrame(rows, index=months, columns=STOCKS, dtype=dtype)


ME = table([[40, 30, 20, NAN]] * 2)
VOL = table([[0.01, 0.02, 0.03, NAN]] * 2)
QUOTED = table([[0.10, 0.10, 0.10, NAN], [0.02, NAN, NAN, NAN]])
PROXY = table([[0.04, NAN, 0.06, NAN], [0.30, 0.30, 0.30, NAN]])
ALL = table([[True] * 4] * 2, bool)


def run(needed=ALL, me=ME, volatility=VOL, quoted=QUOTED, proxy=PROXY):
    return half_spreads(needed, me, volatility, quoted, proxy, RULES)


def test_each_side_of_the_seam_by_hand():
    half, source = run()
    # April 2001: proxies. Stock 2 is equally far from 1 and 3 and takes the lower permno.
    # Stock 4 has no size: decile 10 of 1993-2002, 7.24%.
    assert list(half.loc[200104]) == pytest.approx([0.02, 0.02, 0.03, 0.0362])
    assert list(source.loc[200104]) == ["estimated", "filled", "estimated", "table"]
    # May 2001: quotes only, although proxies exist.
    assert list(half.loc[200105]) == pytest.approx([0.01, 0.01, 0.01, 0.0362])
    assert list(source.loc[200105]) == ["quotes", "filled", "filled", "table"]


def test_the_neighbour_depends_on_volatility_too():
    # Stock 2 lies between 1 and 3 in size, but its volatility is next to that of stock 3.
    half, _ = run(volatility=table([[0.01, 0.03, 0.02, NAN]] * 2))
    assert half.loc[200104, 2] == pytest.approx(0.03)


def test_a_month_without_any_direct_estimate_uses_the_table():
    half, source = run(quoted=QUOTED * NAN)
    # Three stocks with a size: cut points at 22, 24, ... 38, so deciles 1, 5 or 6, and 10.
    assert set(source.loc[200105]) == {"table"}
    assert half.loc[200105, 1] == pytest.approx(0.0051 / 2)
    assert half.loc[200105, 3] == pytest.approx(0.0724 / 2)


def test_only_needed_stocks_get_a_spread_but_all_can_be_neighbours():
    needed = table([[False, True, False, False], [False] * 4], bool)
    half, source = run(needed=needed)
    assert half.loc[200104, 2] == pytest.approx(0.02)  # from stock 1, which is not needed itself
    assert half.notna().sum().sum() == 1
    assert source.notna().sum().sum() == 1


def test_months_before_the_table_are_fine_when_nothing_is_needed():
    months = [192512, 192601]
    empty = table([[NAN] * 4] * 2, months=months)
    needed = table([[False] * 4, [True] * 4], bool, months)
    half, _ = half_spreads(needed, table([[40, 30, 20, 10]] * 2, months=months), empty, empty, empty, RULES)
    assert half.loc[192512].isna().all()
    assert half.loc[192601, 1] == pytest.approx(0.0042)


def test_spreads_outside_the_range_are_refused():
    with pytest.raises(ValueError, match="quoted has 1 values outside"):
        run(quoted=QUOTED.replace(0.02, 2.0))
    with pytest.raises(ValueError, match="proxy has 2 values outside"):
        run(proxy=-PROXY.where(PROXY < 0.1))


def test_tables_must_line_up():
    with pytest.raises(ValueError, match="me and needed have different months"):
        run(me=ME.iloc[:1])
    with pytest.raises(ValueError, match="needed must be true/false"):
        run(needed=ALL.astype(float))


def test_stocks_that_may_trade_includes_those_formed_a_month_ago():
    eligible = table([[True, False, False, False], [False, True, False, False]], bool)
    out = stocks_that_may_trade(eligible)
    assert list(out.loc[200104]) == [True, False, False, False]
    assert list(out.loc[200105]) == [True, True, False, False]


def test_stocks_that_may_trade_covers_the_longest_holding_period():
    """Picked once and never eligible again: the stock may still be held, and traded, until the longest holding ends."""
    months = [196001 + 100 * (i // 12) + i % 12 for i in range(64)]
    eligible = pd.DataFrame({7: [True] + [False] * 63, 8: [False] * 64}, index=months)
    out = stocks_that_may_trade(eligible)
    assert out[7].tolist() == [True] * 61 + [False] * 3
    assert not out[8].any()
    assert out.dtypes.tolist() == [bool, bool]
    assert stocks_that_may_trade(eligible, months=1)[7].tolist() == [True] * 2 + [False] * 62


def trades(rows):
    return pd.DataFrame(rows, columns=["trade_month", "permno", "trade"])


def test_card_phrases_are_weighted_by_trade_size():
    _, source = run()
    charged = trades([(200104, 1, 0.4), (200104, 2, -0.1), (200104, 4, 0.2), (200105, 1, -0.2), (200105, 2, 0.1)])
    # Estimated: 0.4. Table: 0.2. Quotes: 0.2. Filled: 0.1 in each month.
    assert card_phrases(charged, source) == pytest.approx(
        {
            "from closing quotes": 0.2,
            "estimated from prices and volume": 0.4,
            "borrowed from a similar stock": 0.2,
            "rule of thumb": 0.2,
        }
    )


def test_card_phrases_without_trades_are_missing():
    _, source = run()
    assert all(np.isnan(share) for share in card_phrases(trades([]), source).values())


def test_a_trade_without_a_source_is_an_error():
    _, source = run(needed=~ALL)
    with pytest.raises(ValueError, match="1 trades have no spread source"):
        card_phrases(trades([(200104, 1, 0.5)]), source)
    with pytest.raises(ValueError, match="1 trades have no spread source"):
        card_phrases(trades([(200104, 1, 0.5)]), source.astype(object).where(source.notna(), "a new label"))


def costs_of_toy_momentum(panel, daily):
    """The whole path for the toy case: engine, quotes, ladder, net returns. mthret stands in for mthretx."""
    spec = load_spec(f"{TOY}/spec.yaml")
    monthly, held = case_portfolio(spec, panel, case_signal(TOY, panel))
    view = PanelView(panel)
    ret = view.wide("mthret")
    quoted, _ = monthly_quoted_spread(daily, RULES)
    quoted = quoted.reindex(index=ret.index, columns=ret.columns)
    needed = stocks_that_may_trade(view.wide_flag(universe_ff(panel)))
    me = view.wide("mthprc") * view.wide("shrout") / 1000.0
    half, source = half_spreads(needed, me, ret.abs(), quoted, quoted * NAN, RULES)
    return net_returns(monthly, held, ret, half, RULES), half, source


def tiny_panel():
    """Six stocks with constant returns, so the toy case never changes its members."""
    base = make_world(seed=1, n_stocks=6, n_months=24, start=200106, gap_prob=0.0)
    months = sorted(base["yyyymm"].unique())[:15]
    returns = [-0.04, -0.02, 0.00, 0.01, 0.04, 0.06]
    frames = []
    for stock, ret in enumerate(returns):
        first = base[base["permno"] == 10001].iloc[:1]
        frame = pd.concat([first] * 15, ignore_index=True).assign(
            permno=10001 + stock, yyyymm=months, mthret=ret, mthretx=ret, mthdelflg="N", mthprc=50.0 * (1 + ret) ** np.arange(15),
            sharetype="NS", primaryexch="N",
        )
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def test_end_to_end_in_a_tiny_world_by_hand():
    panel = tiny_panel()
    spreads = pd.Series([0.02, 0.01, 0.03, 0.03, 0.004, 0.01], index=range(10001, 10007))
    result, _, source = costs_of_toy_momentum(panel, make_daily_quotes(panel, seed=2, true_spread=spreads).daily)
    out = result.monthly.set_index("yyyymm")
    # Signals from month 12, so holding months 13, 14, 15 = 200206, 200207, 200208.
    assert list(out.index) == [200206, 200207, 200208]
    assert list(out["ret_ls"]) == pytest.approx([0.08] * 3)
    # Long: 0.50 grew to 0.52 and 0.53, so sell 0.02 at 0.002 and 0.03 at 0.005: 0.00019.
    # Short: 0.50 became 0.48 and 0.49, so add 0.02 at 0.010 and 0.01 at 0.005: 0.00025.
    assert list(out["to_long"]) == pytest.approx([0.0, 0.025, 0.025])
    assert list(out["to_short"]) == pytest.approx([0.0, 0.015, 0.015])
    assert list(out["tc_long"]) == pytest.approx([0.0, 0.00019, 0.00019])
    assert list(out["tc_short"]) == pytest.approx([0.0, 0.00025, 0.00025])
    assert list(out["ret_net"]) == pytest.approx([0.08, 0.07956, 0.07956])
    assert card_phrases(result.trades, source)["from closing quotes"] == pytest.approx(1.0)


def test_end_to_end_in_a_made_up_market():
    panel = make_world(seed=11, n_stocks=60, n_months=36, start=200106)
    quotes = make_daily_quotes(
        panel, seed=12, locked_share=0.02, crossed_share=0.02, zero_bid_share=0.02, wide_share=0.02,
        delisting_rows=True, thin_share=0.1,
    )
    result, half, source = costs_of_toy_momentum(panel, quotes.daily)
    trades = result.trades
    labels = np.array([source.loc[m, p] for m, p in zip(trades["trade_month"], trades["permno"])])
    assert {"quotes", "filled"} <= set(labels) <= {"quotes", "filled", "table"}
    # Every trade priced from the stock's own quotes pays exactly half of the planted spread.
    own = trades[labels == "quotes"]
    assert own["half_spread"].to_numpy() == pytest.approx(own["permno"].map(quotes.true_spread).to_numpy() / 2)
    charged = result.monthly.iloc[1:]
    assert (charged["ret_net"] < charged["ret_ls"]).all()
    paid = (trades["trade"].abs() * trades["half_spread"]).sum()
    assert (charged["ret_ls"] - charged["ret_net"]).sum() == pytest.approx(paid)
    assert 0.001 < cost_summary(result.monthly)["avg_spread_paid"] < 0.10
    assert sum(card_phrases(trades, source).values()) == pytest.approx(1.0)
