import pandas as pd

from pot.costs.rules import load_cost_rules
from pot.data.months import month_range
from pot.synth.public_signals import SIGNAL_COLUMNS, make_price_level, make_public_signals
from pot.synth.world import make_world

PANEL = make_world(seed=3, n_stocks=80, n_months=60)
SIGNALS = make_public_signals(PANEL, seed=5)
MEASURES = ["BidAskSpread", "RealizedVol", "IdioVol3F"]


def test_the_table_is_long_with_one_row_per_known_stock_month():
    assert list(SIGNALS.columns) == SIGNAL_COLUMNS == ["permno", "yyyymm", *MEASURES]
    assert not SIGNALS.duplicated(["permno", "yyyymm"]).any()
    known = set(zip(PANEL["permno"], PANEL["yyyymm"]))
    assert set(zip(SIGNALS["permno"], SIGNALS["yyyymm"])) < known


def test_some_stock_months_and_some_single_values_are_missing():
    assert 0.9 < len(SIGNALS) / len(PANEL) < 1.0
    for name in MEASURES:
        assert 0.0 < SIGNALS[name].isna().mean() < 0.15, name


def test_values_are_plausible_decimals():
    assert SIGNALS["BidAskSpread"].dropna().between(0.0005, 0.3).all()
    assert 0.005 < SIGNALS["BidAskSpread"].median() < 0.05
    assert SIGNALS["RealizedVol"].dropna().between(0.002, 0.2).all()
    both = SIGNALS.dropna()
    assert (both["IdioVol3F"] < both["RealizedVol"]).all()


def test_small_stocks_have_wider_spreads():
    rows = SIGNALS.merge(PANEL, on=["permno", "yyyymm"])
    size = rows["mthprc"] * rows["shrout"]
    small = size < size.median()
    assert rows.loc[small, "BidAskSpread"].median() > 1.3 * rows.loc[~small, "BidAskSpread"].median()


def test_the_same_seed_gives_the_same_table():
    pd.testing.assert_frame_equal(SIGNALS, make_public_signals(PANEL, seed=5))
    assert not SIGNALS.equals(make_public_signals(PANEL, seed=6))


def test_the_price_level_rises_slowly_and_covers_the_base_month():
    base = load_cost_rules().deflator_base_month
    for months in (month_range(196301, 196512), month_range(200106, 200312)):
        level = make_price_level(months)
        assert set(months) | {base} <= set(level.index)
        assert list(level.index) == month_range(level.index[0], level.index[-1])
        growth = level.pct_change().dropna()
        assert (level > 0).all() and growth.between(0.0005, 0.01).all()
