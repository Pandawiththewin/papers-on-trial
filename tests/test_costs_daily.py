import pandas as pd
import pytest

from pot.synth.daily import DAILY_COLUMNS, make_daily_quotes
from pot.synth.world import make_world

PANEL = make_world(seed=3, n_stocks=12, n_months=24, start=200101)


def spread_of(daily):
    return (daily["dlyask"] - daily["dlybid"]) / ((daily["dlyask"] + daily["dlybid"]) / 2)


def test_columns_and_days_per_month():
    quotes = make_daily_quotes(PANEL, seed=1)
    assert list(quotes.daily.columns) == DAILY_COLUMNS
    days = quotes.daily.groupby(["permno", quotes.daily["dlycaldt"].dt.to_period("M")]).size()
    assert len(days) == len(PANEL)
    assert days.between(20, 23).all()
    assert set(quotes.daily["dlydelflg"]) == {"N"}
    assert set(quotes.daily["dlyprcflg"]) == {"TR", "BA"}


def test_every_clean_quote_has_the_planted_spread():
    quotes = make_daily_quotes(PANEL, seed=1)
    planted = quotes.daily["permno"].map(quotes.true_spread)
    assert spread_of(quotes.daily).to_numpy() == pytest.approx(planted.to_numpy())
    assert quotes.true_spread.nunique() == PANEL["permno"].nunique()


def test_same_seed_same_quotes():
    first, again, other = (make_daily_quotes(PANEL, seed=s, locked_share=0.1).daily for s in (1, 1, 2))
    pd.testing.assert_frame_equal(first, again)
    assert not first["dlybid"].equals(other["dlybid"])


def test_a_chosen_spread_is_used():
    chosen = pd.Series(0.02, index=PANEL["permno"].unique())
    quotes = make_daily_quotes(PANEL, seed=1, true_spread=chosen)
    assert spread_of(quotes.daily).to_numpy() == pytest.approx(0.02)


def test_awkward_days_are_planted_in_the_asked_share():
    asked = {"locked_share": 0.05, "crossed_share": 0.04, "zero_bid_share": 0.03, "wide_share": 0.02}
    daily = make_daily_quotes(PANEL, seed=1, **asked).daily
    spread = spread_of(daily)
    assert (daily["dlybid"] == daily["dlyask"]).mean() == pytest.approx(0.05, abs=0.01)
    assert (daily["dlybid"] > daily["dlyask"]).mean() == pytest.approx(0.04, abs=0.01)
    assert (daily["dlybid"] == 0).mean() == pytest.approx(0.03, abs=0.01)
    assert ((spread > 0.5) & (daily["dlybid"] > 0)).mean() == pytest.approx(0.02, abs=0.01)


def test_delisting_rows_come_after_the_last_month_of_stocks_that_leave():
    quotes = make_daily_quotes(PANEL, seed=1, delisting_rows=True)
    flagged = quotes.daily[quotes.daily["dlydelflg"] == "Y"]
    last = PANEL.groupby("permno")["yyyymm"].max()
    assert set(flagged["permno"]) == set(last[last < PANEL["yyyymm"].max()].index)
    assert len(flagged) > 0
    # Their quotes would pass every other screen, so only the flag can keep them out.
    assert spread_of(flagged).between(0.3, 0.5).all()


def test_thin_months_have_eleven_usable_days():
    quotes = make_daily_quotes(PANEL, seed=1, thin_share=0.2)
    daily = quotes.daily.assign(yyyymm=quotes.daily["dlycaldt"].dt.year * 100 + quotes.daily["dlycaldt"].dt.month)
    usable = daily[daily["dlybid"] > 0].groupby(["permno", "yyyymm"]).size()
    thin = pd.MultiIndex.from_frame(quotes.thin_months)
    assert len(thin) == round(0.2 * len(PANEL))
    assert (usable.loc[thin] == 11).all()
    assert (usable.drop(thin) >= 20).all()
