import hashlib

import numpy as np
import pandas as pd
import pytest

from pot.data.contract import validate_monthly
from pot.data.months import month_index
from pot.synth.world import make_world


def test_same_seed_gives_identical_world():
    pd.testing.assert_frame_equal(make_world(seed=7, n_stocks=40, n_months=60), make_world(seed=7, n_stocks=40, n_months=60))


def test_different_seeds_differ():
    a = make_world(seed=1, n_stocks=40, n_months=60)
    b = make_world(seed=2, n_stocks=40, n_months=60)
    assert not a["mthret"].head(50).equals(b["mthret"].head(50))


def test_premium_until_changes_nothing_before_that_month():
    plain = make_world(seed=7, n_stocks=40, n_months=60, premium_sd=0.02)
    fading = make_world(seed=7, n_stocks=40, n_months=60, premium_sd=0.02, premium_until=196512)
    early = plain["yyyymm"] <= 196512
    assert plain.loc[early, "mthret"].equals(fading.loc[early, "mthret"])
    assert not plain.loc[~early, "mthret"].equals(fading.loc[~early, "mthret"])


def test_world_satisfies_the_contract():
    validate_monthly(make_world(seed=3, n_stocks=40, n_months=60))


def test_world_contains_the_hazards_tests_need():
    panel = make_world(seed=4, n_stocks=300, n_months=120)
    last_month = panel["yyyymm"].max()
    ends = panel.groupby("permno")["yyyymm"].max()
    assert (ends < last_month).any(), "some stocks must stop trading early"
    index = panel["yyyymm"].map(month_index)
    steps = index.groupby(panel["permno"]).diff().dropna()
    assert (steps > 1).any(), "some stocks must have missing months"
    assert (panel["sharetype"] != "NS").any(), "some rows must fail the common-share filter"
    assert (panel["mthprc"] > 0).all()


OLD_COLUMNS = [
    "permno", "yyyymm", "mthret", "mthprc", "shrout", "primaryexch", "sharetype", "securitytype", "securitysubtype",
    "usincflg", "issuertype", "conditionaltype", "tradingstatusflg",
]
# Read from make_world before it had any other column: number of rows, first and last return, price and
# share count, and a fingerprint of the whole table with twelve digits of every number.
PINNED = [
    (dict(seed=1), 58100, (-0.1423573227851084, -0.002891544349009456), (14.901150942820099, 49.76375993173309),
     (28494.252492631967, 85369.89862126966), "f143fe64f20ae32c5ce9012021c5ad623869991fa95fc32746094dbbc0f44ea9"),
    (dict(seed=7, n_stocks=40, n_months=60, premium_sd=0.02, premium_until=196512), 1907,
     (-0.10876834045659985, 0.10488356486936852), (32.45667299712803, 34.817855243866745),
     (13311.218213118455, 7586.6367491811925), "a05c6bf5d42e915f972066d382a53376bc57b140d44a9b2dce60a0a1e9dd4d21"),
    (dict(seed=11, n_stocks=60, n_months=36, start=200106), 1896,
     (-0.07859413175998194, 0.11013403140920569), (6.468965643220345, 85.60464558028754),
     (29580.66717955767, 167954.34938834247), "0d02614e1bb05caabd0ae3755fc0cd892d7b1755ecb4c5566af9fc74bad2073e"),
]


@pytest.mark.parametrize("options,rows,returns,prices,shares,fingerprint", PINNED)
def test_the_older_columns_never_change(options, rows, returns, prices, shares, fingerprint):
    panel = make_world(**options)
    assert len(panel) == rows
    assert list(panel.columns[: len(OLD_COLUMNS)]) == OLD_COLUMNS
    for name, ends in (("mthret", returns), ("mthprc", prices), ("shrout", shares)):
        assert (panel[name].iloc[0], panel[name].iloc[-1]) == ends
    text = panel[OLD_COLUMNS].to_csv(index=False, lineterminator="\n", float_format="%.12g")
    assert hashlib.sha256(text.encode()).hexdigest() == fingerprint


# The columns added next, read before the industry code existed.
SECOND_COLUMNS = ["mthretx", "mthdelflg", "mthvol"]
PINNED_SECOND = [
    (dict(seed=1),
     "fc1ba671fbc59461c74fc5f98d9a47327486561068def9b9e3c263d9e4317e8e"),
    (dict(seed=7, n_stocks=40, n_months=60, premium_sd=0.02, premium_until=196512),
     "28c8135293fe6edfcd9fd1c3ad26bb613d77d7785765ab4079a51ea2ffe111c6"),
    (dict(seed=11, n_stocks=60, n_months=36, start=200106),
     "ba32a5094711ed86398c82484e57d4ea3e876eb884773d59c1bb5e57b3c3f570"),
]


@pytest.mark.parametrize("options,fingerprint", PINNED_SECOND)
def test_the_second_set_of_columns_never_changes(options, fingerprint):
    panel = make_world(**options)
    assert list(panel.columns) == OLD_COLUMNS + SECOND_COLUMNS + ["siccd"]
    text = panel[SECOND_COLUMNS].to_csv(index=False, lineterminator="\n", float_format="%.12g")
    assert hashlib.sha256(text.encode()).hexdigest() == fingerprint


WORLD = make_world(seed=4, n_stocks=200, n_months=120)


def test_only_the_last_row_of_a_stock_that_leaves_is_a_delisting():
    last = WORLD.groupby("permno")["yyyymm"].transform("max")
    leaves = (WORLD["yyyymm"] == last) & (last < WORLD["yyyymm"].max())
    assert leaves.any()
    assert list(WORLD["mthdelflg"]) == list(np.where(leaves, "Y", "N"))


def test_the_return_without_dividends_is_lower_in_dividend_months_only():
    paid = WORLD["mthret"] - WORLD["mthretx"]
    pays = WORLD["mthretx"] != WORLD["mthret"]
    assert 0.05 < pays.mean() < 0.35
    assert paid[pays].between(0.001, 0.02).all()
    by_stock = pays.groupby(WORLD["permno"]).any()
    assert by_stock.any() and not by_stock.all()


def test_volume_is_in_single_shares_and_fits_the_size_of_the_stock():
    turnover = WORLD["mthvol"] / (WORLD["shrout"] * 1000.0)  # shrout is in thousands
    assert (WORLD["mthvol"] > 0).all()
    assert turnover.between(0.002, 2.0).all()
    assert 0.03 < turnover.median() < 0.10


def test_a_few_stocks_are_financial_and_some_change_industry_once():
    world = make_world(seed=1)
    assert world["siccd"].dtype == "int64"
    assert world["siccd"].between(100, 9999).all()
    financial = world["siccd"].between(6000, 6999)
    assert 0.02 < financial.groupby(world["permno"]).any().mean() < 0.15
    changes = (world.groupby("permno")["siccd"].diff().fillna(0) != 0).groupby(world["permno"]).sum()
    assert changes.max() == 1
    assert 0.03 < changes.mean() < 0.20
    moved = financial.groupby(world["permno"]).nunique() == 2
    assert moved.any(), "some stock must become financial or stop being so"
