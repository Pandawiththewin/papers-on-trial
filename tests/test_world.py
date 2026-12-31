import pandas as pd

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
