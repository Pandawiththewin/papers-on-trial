import numpy as np
import pandas as pd
import pytest

from pot.costs.rules import load_cost_rules
from pot.costs.table import SpreadInputs, build_spread_table
from pot.data.months import month_range
from pot.data.universe import universe_ff
from pot.data.view import PanelView
from pot.synth.daily import make_daily_quotes
from pot.synth.public_signals import make_price_level, make_public_signals
from pot.synth.world import make_world

RULES = load_cost_rules()
NAN = np.nan
MONTHS = [200103, 200104, 200105, 200106]  # two months before the quotes start and two after


def small_panel(months=MONTHS, stocks=(1, 2, 3, 4)):
    """Every stock: $10, 1.68 million shares a day for 21 days, so $16.8 million a day before any divisor."""
    base = make_world(seed=1, n_stocks=1, n_months=24, gap_prob=0.0).iloc[:1]
    rows = [
        base.assign(permno=stock, yyyymm=month, mthprc=10.0, shrout=1000.0 * (10 - stock), mthvol=16_800_000.0,
                    primaryexch="N", sharetype="NS", mthdelflg="N")
        for stock in stocks for month in months
    ]
    return pd.concat(rows, ignore_index=True)


def signals(panel, hl=0.04, vol=0.001):
    return panel[["permno", "yyyymm"]].assign(BidAskSpread=hl, RealizedVol=vol, IdioVol3F=vol)


def flat_level(panel):
    return pd.Series(1.0, index=sorted({*panel["yyyymm"], RULES.deflator_base_month}))


def quotes(panel, spread=0.02):
    late = panel[panel["yyyymm"] >= RULES.quote_era_start]
    return make_daily_quotes(late, 3, pd.Series(spread, index=late["permno"].unique())).daily


def build(panel, public=None, daily="made"):
    daily = quotes(panel) if isinstance(daily, str) else daily
    public = signals(panel) if public is None else public
    return build_spread_table(panel, SpreadInputs(daily, public, flat_level(panel)), RULES)


def test_each_side_of_the_seam_by_hand():
    table = build(small_panel())
    # Before May 2001: 16.8 million shares * $10 / 21 = $8 million a day, cube root 200; volatility 0.001 to
    # the two thirds is 0.01; so 8 * 0.01 / 200 = 0.0004. Mean with 0.04: 0.0202. Half: 0.0101.
    assert table.half.loc[[200103, 200104]].to_numpy() == pytest.approx(0.0101)
    assert (table.source.loc[[200103, 200104]] == "estimated").all(axis=None)
    # From May 2001: the quoted spread is 0.02, so half is 0.01.
    assert table.half.loc[[200105, 200106]].to_numpy() == pytest.approx(0.01)
    assert (table.source.loc[[200105, 200106]] == "quotes").all(axis=None)
    assert table.dropped_rows == {"daily_quotes": 0, "public_signals": 0}


def test_a_stock_without_a_direct_estimate_borrows_one():
    panel = small_panel()
    panel.loc[panel["permno"] == 2, "mthvol"] = NAN
    public = signals(panel)
    public.loc[public["permno"] == 1, "BidAskSpread"] = 0.06
    public = public[public["permno"] != 2]
    daily = quotes(panel)
    table = build(panel, public, daily[daily["permno"] != 2])
    assert list(table.source[2]) == ["filled"] * 4
    # Stocks 1 and 3 are equally close in size. Without a volatility for stock 2 the lower number wins.
    assert table.half.loc[200103, 2] == pytest.approx((0.06 + 0.0004) / 4)
    assert table.half.loc[200105, 2] == pytest.approx(0.01)


def test_the_fill_uses_the_idiosyncratic_volatility():
    panel = small_panel(stocks=(1, 2, 3))
    panel["mthvol"] = NAN
    public = signals(panel)
    stock = public["permno"]
    public["BidAskSpread"] = stock.map({1: 0.06, 2: NAN, 3: 0.02})
    public["IdioVol3F"] = stock.map({1: 0.01, 2: 0.03, 3: 0.02})  # stock 2 is next to stock 3
    public["RealizedVol"] = stock.map({1: 0.02, 2: 0.03, 3: 0.01})  # and here it would be next to stock 1
    assert build(panel, public).half.loc[200103, 2] == pytest.approx(0.01)


def test_a_month_without_any_direct_estimate_uses_the_table():
    panel = small_panel()
    panel.loc[panel["yyyymm"] == 200104, "mthvol"] = NAN
    public = signals(panel)
    table = build(panel, public[public["yyyymm"] != 200104])
    assert set(table.source.loc[200104]) == {"table"}
    assert set(table.source.loc[200103]) == {"estimated"}
    # Stock 1 is the largest: decile 1 of 1993-2002 is 0.51%.
    assert table.half.loc[200104, 1] == pytest.approx(0.0051 / 2)


def test_no_spread_where_none_is_needed():
    panel = small_panel()
    panel.loc[panel["permno"] == 4, "sharetype"] = "AD"
    panel.loc[(panel["permno"] == 3) & (panel["yyyymm"] >= 200104), "sharetype"] = "AD"
    table = build(panel)
    assert table.half[4].isna().all() and table.source[4].isna().all()
    # Stock 3 was last eligible in March. A portfolio formed then may hold it for years, so it keeps a spread.
    assert table.half[3].notna().all() and table.source[3].notna().all()


def test_a_panel_that_ends_before_the_quotes_needs_none():
    panel = small_panel(months=[199911, 199912, 200001])
    table = build(panel, daily=None)
    assert set(table.source.to_numpy().ravel()) == {"estimated"}


def test_missing_quotes_in_the_quote_era_are_an_error():
    with pytest.raises(ValueError, match="daily quotes are needed for 2 months"):
        build(small_panel(), daily=None)


def test_unknown_stocks_and_months_are_dropped_and_counted():
    panel = small_panel()
    wider = small_panel(months=[200102, *MONTHS, 200107], stocks=(1, 2, 3, 4, 9))
    public, daily = signals(wider), quotes(wider)
    table = build(panel, public, daily)
    plain = build(panel)
    pd.testing.assert_frame_equal(table.half, plain.half)
    pd.testing.assert_frame_equal(table.source, plain.source)
    # Public: 5 stocks * 6 months - 4 * 4. Daily: stock 9 in May, June and July, the others in July only.
    days = {5: 23, 6: 21, 7: 22}  # weekdays of 2001
    assert table.dropped_rows == {"daily_quotes": days[5] + days[6] + 5 * days[7], "public_signals": 14}


def test_an_empty_exchange_counts_as_unknown():
    panel = small_panel()
    # An exchange lost in April: still needed there, because the stock may be sold, but without an estimate of its own.
    panel.loc[(panel["permno"] == 1) & (panel["yyyymm"] == 200104), "primaryexch"] = ""
    assert build(panel).source.loc[200104, 1] == "filled"


def test_problems_in_the_public_table_are_counted_without_values():
    panel = small_panel()
    public = signals(panel)
    with pytest.raises(ValueError, match="public signals: 1 duplicate"):
        build(panel, pd.concat([public, public.iloc[:1]]))
    with pytest.raises(ValueError, match=r"public signals: missing columns \['IdioVol3F'\]"):
        build(panel, public.drop(columns="IdioVol3F"))


def test_a_negative_price_counts_as_its_size():
    panel = small_panel()
    panel.loc[panel["yyyymm"] == 200104, "mthvol"] = NAN
    public = signals(panel)
    public = public[public["yyyymm"] != 200104]  # April falls to the table, where only the size counts
    table = build(panel.assign(mthprc=-panel["mthprc"]), public, quotes(panel))
    pd.testing.assert_frame_equal(table.half, build(panel, public).half)


def test_every_stock_that_may_trade_gets_a_spread_in_a_made_up_market():
    panel = make_world(seed=11, n_stocks=60, n_months=48, start=199906)
    late = panel[panel["yyyymm"] >= RULES.quote_era_start]
    daily = make_daily_quotes(late, seed=12, delisting_rows=True, thin_share=0.1).daily
    inputs = SpreadInputs(daily, make_public_signals(panel, 13), make_price_level(month_range(199906, 200305)))
    table = build_spread_table(panel, inputs, RULES)
    view = PanelView(panel)
    eligible = view.wide_flag(universe_ff(panel))
    assert table.half.index.equals(eligible.index) and table.half.columns.equals(eligible.columns)
    assert table.half.notna().to_numpy()[eligible.to_numpy()].all()
    early = table.source.index < RULES.quote_era_start
    # Only a stock without a row that month has no size and falls to the table. It cannot be held then.
    present = view.wide("mthprc").notna()
    assert set(table.source.where(present)[early].stack().dropna()) == {"estimated", "filled"}
    assert set(table.source.where(present)[~early].stack().dropna()) == {"quotes", "filled"}
    assert set(table.source.where(~present).stack().dropna()) == {"table"}


def test_later_data_never_moves_an_earlier_spread():
    """The caps on the estimates are pooled over months. Months of the quote era must not count."""
    panel = make_world(seed=14, n_stocks=60, n_months=48, start=199906)
    quote_era = panel["yyyymm"] >= RULES.quote_era_start
    panel.loc[quote_era, "mthvol"] /= 1000.0  # so the later estimates of both kinds are far above the earlier ones
    public = make_public_signals(panel, 15)
    public.loc[public["yyyymm"] >= RULES.quote_era_start, "BidAskSpread"] = 0.3
    level = make_price_level(month_range(199906, 200305))
    daily = make_daily_quotes(panel[quote_era], seed=16).daily

    full = build_spread_table(panel, SpreadInputs(daily, public, level), RULES)
    cut = build_spread_table(panel[~quote_era], SpreadInputs(None, public, level), RULES)
    assert (cut.source == "estimated").to_numpy().sum() > 500
    for name in ("half", "source"):
        early = getattr(full, name).loc[cut.half.index, cut.half.columns]
        pd.testing.assert_frame_equal(early, getattr(cut, name), check_exact=True)
