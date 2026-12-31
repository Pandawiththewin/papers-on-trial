import numpy as np
import pandas as pd
import pytest

from pot.costs.fill import fill_from_nearest, size_deciles, table_spread
from pot.costs.rules import load_cost_rules

RULES = load_cost_rules()
NAN = np.nan


def table(rows, months=(200106,), stocks=None):
    return pd.DataFrame(rows, index=list(months), columns=stocks or list(range(1, len(rows[0]) + 1)), dtype=float)


def filled(direct, me, volatility, stocks=None):
    return fill_from_nearest(table([direct], stocks=stocks), table([me], stocks=stocks), table([volatility], stocks=stocks)).iloc[0]


def test_nearest_in_two_ranks_by_hand():
    # Size ranks 0, 1/4, 1/2, 3/4, 1. Volatility ranks 1/4, 1, 0, 1/2, 3/4.
    # Stock 3 is at (0.50, 0.00). Distances squared: stock 1 at (0, .25): .3125; stock 2 at (.25, 1): 1.0625;
    # stock 4 at (.75, .50): .3125; stock 5 at (1, .75): .8125. Stocks 1 and 4 tie: the lower permno wins.
    me, vol = [10, 20, 30, 40, 50], [0.02, 0.05, 0.01, 0.03, 0.04]
    out = filled([0.01, 0.02, NAN, 0.04, 0.05], me, vol)
    assert list(out) == [0.01, 0.02, 0.01, 0.04, 0.05]
    # Without stock 1 the neighbour is stock 4.
    assert filled([NAN, 0.02, NAN, 0.04, 0.05], me, vol)[3] == 0.04


def test_volatility_can_outweigh_size():
    # Stock 2 is next to stock 1 in size but at the other end in volatility; stock 3 matches better.
    # Ranks: size 0, 1/3, 2/3, 1; volatility 0, 1, 2/3, 1/3. Stock 2 to 1: 1/9 + 1; to 3: 1/9 + 1/9.
    out = filled([0.01, NAN, 0.03, 0.04], [1, 2, 3, 4], [0.1, 0.9, 0.5, 0.3])
    assert out[2] == 0.03


def test_size_alone_when_volatility_is_missing():
    # Stock 4 has no volatility. By size its neighbours are 3 (one rank away) and 1 (three away).
    out = filled([0.01, NAN, 0.03, NAN], [1, 2, 3, 4], [0.1, 0.2, 0.9, NAN])
    assert out[4] == 0.03


def test_a_donor_without_volatility_serves_only_size_matches():
    # Stock 2 has no volatility, so stock 1 (which has one) takes from stock 3; stock 4 matches on size.
    out = filled([NAN, 0.02, 0.03, NAN], [1, 2, 4, 3], [0.1, NAN, 0.2, NAN])
    assert out[1] == 0.03
    assert out[4] == 0.02  # sizes 2 and 4 are equally near to 3, and stock 2 has the lower permno


def test_size_alone_when_no_donor_has_volatility():
    assert filled([NAN, 0.02, 0.03], [1, 2, 3], [0.1, NAN, NAN])[1] == 0.02


def test_ties_go_to_the_lowest_permno_whatever_the_column_order():
    out = filled([0.09, NAN, 0.01], [1, 2, 3], [NAN, NAN, NAN], stocks=[90, 50, 10])
    assert out[50] == 0.01


def test_no_size_or_no_donor_leaves_a_gap():
    out = filled([0.01, NAN, NAN], [1, NAN, 0], [0.1, 0.1, 0.1])
    assert np.isnan(out[2]) and np.isnan(out[3])
    assert np.isnan(filled([NAN, NAN], [1, 2], [0.1, 0.2])).all()


def test_a_donor_without_size_cannot_be_matched():
    assert np.isnan(filled([0.01, NAN], [NAN, 1], [0.1, 0.1])[2])


def test_only_the_same_month_is_used():
    months = (200106, 200107)
    direct = table([[0.01, NAN], [NAN, NAN]], months)
    out = fill_from_nearest(direct, table([[1, 2]] * 2, months), table([[1, 2]] * 2, months))
    assert out.loc[200106, 2] == 0.01
    assert out.loc[200107].isna().all()


def test_only_wanted_stocks_are_filled():
    wanted = pd.DataFrame([[True, True, False]], index=[200106], columns=[1, 2, 3])
    out = fill_from_nearest(table([[0.01, NAN, NAN]]), table([[1, 2, 3]]), table([[1, 2, 3]]), wanted)
    assert out.loc[200106, 2] == 0.01
    assert np.isnan(out.loc[200106, 3])


def test_many_targets_match_a_slow_search():
    rng = np.random.default_rng(1)
    n = 1300
    me, vol, direct = (pd.Series(rng.random(n), index=range(n)) for _ in range(3))
    direct[rng.random(n) < 0.6] = NAN
    out = filled(list(direct), list(me), list(vol), stocks=list(range(n)))
    x, y = (me.rank() - 1) / (n - 1), (vol.rank() - 1) / (n - 1)
    donors = direct.dropna().index
    for stock in direct.index[direct.isna()][::25]:
        distance = (x[donors] - x[stock]) ** 2 + (y[donors] - y[stock]) ** 2
        assert out[stock] == direct[distance.idxmin()]


def test_size_deciles_by_hand():
    # Twenty stocks: two per decile, the largest first. No market value means decile 10.
    me = table([[float(k) for k in range(1, 21)] + [NAN, 0.0]])
    out = size_deciles(me).iloc[0]
    assert out[20] == out[19] == 1
    assert out[18] == 2
    assert out[2] == out[1] == 10
    assert out[21] == out[22] == 10


@pytest.mark.parametrize(
    "month, largest, smallest",
    [
        (192601, 0.0084, 0.0654), (194512, 0.0084, 0.0654), (194601, 0.0052, 0.0184), (196212, 0.0052, 0.0184),
        (196301, 0.0061, 0.0395), (198212, 0.0061, 0.0395), (198301, 0.0081, 0.0774), (199212, 0.0081, 0.0774),
        (199301, 0.0051, 0.0724), (200212, 0.0051, 0.0724), (200301, 0.0010, 0.0302), (201612, 0.0010, 0.0302),
        (201701, 0.0008, 0.0249), (202512, 0.0008, 0.0249),
    ],
)
def test_table_values_at_the_edges_of_each_era(month, largest, smallest):
    out = table_spread(table([[float(k) for k in range(1, 11)]], (month,)), RULES).iloc[0]
    assert out[10] == pytest.approx(largest)
    assert out[1] == pytest.approx(smallest)


def test_months_before_the_table_are_an_error():
    with pytest.raises(ValueError, match="2 months"):
        table_spread(table([[1.0]] * 3, (192511, 192512, 192601)), RULES)
