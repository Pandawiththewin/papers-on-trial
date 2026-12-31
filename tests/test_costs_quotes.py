import numpy as np
import pandas as pd
import pytest

from pot.costs.quotes import QuoteError, monthly_quoted_spread
from pot.costs.rules import load_cost_rules
from pot.synth.daily import make_daily_quotes
from pot.synth.world import make_world

RULES = load_cost_rules()
NAN = np.nan


def days(quotes, permno=1, month="2001-06", flag="N"):
    """One row per (bid, ask) pair, on consecutive business days."""
    dates = pd.bdate_range(f"{month}-01", periods=len(quotes))
    frame = pd.DataFrame(quotes, columns=["dlybid", "dlyask"], dtype=float)
    return frame.assign(permno=permno, dlycaldt=dates, dlydelflg=flag)


GOOD = [(99.0, 101.0)] * 12  # spread 2 / 100


def spread(daily):
    return monthly_quoted_spread(daily, RULES)


def test_mean_over_days_by_hand():
    # Eight days at 2 / 100 and four at 4 / 100: 0.32 / 12.
    full, valid = spread(days([(99.0, 101.0)] * 8 + [(98.0, 102.0)] * 4))
    assert full.loc[200106, 1] == pytest.approx(0.32 / 12)
    assert valid.loc[200106, 1] == 12


def test_eleven_valid_days_are_not_enough():
    full, valid = spread(days(GOOD[:11]))
    assert np.isnan(full.loc[200106, 1])
    assert valid.loc[200106, 1] == 11


@pytest.mark.parametrize(
    "bad",
    [
        (100.0, 100.0),  # locked
        (101.0, 100.0),  # crossed
        (0.0, 0.5),  # no bid
        (-1.0, 1.0),
        (NAN, 101.0),
        (99.0, NAN),
        (50.0, 100.0),  # 50 / 75 is above one half
    ],
)
def test_each_screen_drops_the_day(bad):
    full, valid = spread(days(GOOD + [bad]))
    assert full.loc[200106, 1] == pytest.approx(0.02)
    assert valid.loc[200106, 1] == 12
    # The dropped day does not help to reach twelve either.
    full, valid = spread(days(GOOD[:11] + [bad]))
    assert np.isnan(full.loc[200106, 1])
    assert valid.loc[200106, 1] == 11


def test_a_spread_of_exactly_one_half_is_kept():
    full, _ = spread(days([(3.0, 5.0)] * 12))  # 2 / 4
    assert full.loc[200106, 1] == 0.5


def test_delisting_rows_are_ignored():
    daily = pd.concat([days(GOOD), days([(80.0, 120.0)], flag="Y")])  # same date as the first good day
    full, valid = spread(daily)
    assert full.loc[200106, 1] == pytest.approx(0.02)
    assert valid.loc[200106, 1] == 12


def test_calendar_is_complete_and_every_stock_keeps_its_column():
    daily = pd.concat([days(GOOD, 1, "2001-11"), days(GOOD, 1, "2002-02"), days([(0.0, 1.0)] * 12, 2, "2001-11")])
    full, valid = spread(daily)
    assert list(full.index) == [200111, 200112, 200201, 200202]
    assert list(full.columns) == [1, 2]
    assert full[2].isna().all()
    assert list(valid[1]) == [12, 0, 0, 12]
    assert list(valid[2]) == [0, 0, 0, 0]


def test_planted_spreads_are_recovered_through_every_awkward_case():
    panel = make_world(seed=5, n_stocks=40, n_months=24, start=200101)
    quotes = make_daily_quotes(
        panel, seed=6, locked_share=0.03, crossed_share=0.03, zero_bid_share=0.03, wide_share=0.03,
        delisting_rows=True, thin_share=0.1,
    )
    full, valid = spread(quotes.daily)
    found = full.stack().dropna()
    planted = quotes.true_spread.loc[found.index.get_level_values("permno")]
    assert found.to_numpy() == pytest.approx(planted.to_numpy())
    thin = pd.MultiIndex.from_frame(quotes.thin_months[["yyyymm", "permno"]])
    assert not thin.isin(found.index).any()
    assert (valid.stack().loc[thin] <= 11).all()
    # All other stock-months have at least twenty days, and losing nine of them is very unlikely.
    assert len(found) == len(panel) - len(thin)


def test_missing_columns_are_named():
    with pytest.raises(QuoteError, match=r"missing columns: \['dlyask', 'dlybid'\]"):
        spread(days(GOOD).drop(columns=["dlybid", "dlyask"]))


def test_wrong_types_are_named():
    with pytest.raises(QuoteError, match="dlybid must be float"):
        spread(days(GOOD).astype({"dlybid": str}))
    with pytest.raises(QuoteError, match="dlycaldt must be a date"):
        spread(days(GOOD).astype({"dlycaldt": str}))
    with pytest.raises(QuoteError, match="permno must be integer"):
        spread(days(GOOD).astype({"permno": float}))


def test_unknown_delisting_flags_are_counted_and_not_shown():
    daily = days(GOOD)
    daily.loc[0, "dlydelflg"] = "secret"
    with pytest.raises(QuoteError) as error:
        spread(daily)
    assert "dlydelflg" in str(error.value) and "1 rows" in str(error.value)
    assert "secret" not in str(error.value)


def test_duplicate_days_are_counted():
    with pytest.raises(QuoteError, match="1 duplicate"):
        spread(pd.concat([days(GOOD), days(GOOD[:1])]))


def test_no_rows_is_an_error():
    with pytest.raises(QuoteError, match="no rows"):
        spread(days(GOOD).iloc[:0])
