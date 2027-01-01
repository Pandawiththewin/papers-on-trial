"""The made-up world in which accounts predict returns: what is planted, and that nothing else is."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pot.battery.accounts import poisoned_after
from pot.battery.null_world import null_accounts
from pot.data.accounts import panel_accounts
from pot.data.contract import validate_monthly
from pot.data.view import PanelView
from pot.synth.accounts_effect import plant_accounts_effect
from pot.synth.world import make_world
from pot.trial.runner import load_signal_function
from pot.trial.spec import load_spec

GROWTH, YIELD = "cases/toy_asset_growth", "cases/toy_earnings_yield"
WORLD = make_world(seed=4, n_stocks=50, n_months=120, gap_prob=0.03)
ACCOUNTS = null_accounts(WORLD, 4)
PREMIUM = 0.01
PLANTED = plant_accounts_effect(WORLD, ACCOUNTS, PREMIUM)
MONEY = ["mthret", "mthretx", "mthprc"]


def signal(case, panel, accounts=ACCOUNTS):
    spec = load_spec(Path(case, "spec.yaml"))
    return load_signal_function(case)(PanelView(panel, panel_accounts(spec, accounts, panel)))


def standard_ranks(table):
    ranks = table.rank(axis=1)
    return ranks.sub(ranks.mean(axis=1), axis=0).div(ranks.std(axis=1, ddof=0), axis=0).fillna(0.0)


def added(after, before, column="mthret"):
    return PanelView(after).wide(column) - PanelView(before).wide(column)


def test_the_premium_is_exactly_what_last_months_accounts_say():
    """Worked out again from the finished panel, with the signals of the two toy cases."""
    expected = PREMIUM / np.sqrt(2) * (standard_ranks(signal(YIELD, PLANTED)) - standard_ranks(signal(GROWTH, PLANTED)))
    found = added(PLANTED, WORLD)
    untouched = PanelView(PLANTED).wide("mthret") > -0.95  # a return never goes below the lowest of make_world
    expected = expected.shift(1, fill_value=0.0).where(untouched)
    assert found.where(untouched).to_numpy() == pytest.approx(expected.to_numpy(), abs=1e-12, nan_ok=True)
    assert found.loc[196501:].std(axis=1).mean() == pytest.approx(PREMIUM, rel=0.2)
    assert found.mean(axis=1).abs().max() < 0.005  # the average stock gains nothing


def test_returns_and_prices_stay_consistent():
    validate_monthly(PLANTED)
    pd.testing.assert_frame_equal(PLANTED.drop(columns=MONEY), WORLD.drop(columns=MONEY))
    dividend = [(panel["mthret"] - panel["mthretx"]).to_numpy() for panel in (PLANTED, WORLD)]
    assert dividend[0] == pytest.approx(dividend[1], abs=1e-12)
    before = PLANTED.groupby("permno").shift(1)
    follows = PLANTED["yyyymm"].map(lambda m: 12 * (m // 100) + m % 100).diff().eq(1) & before["mthprc"].notna()
    assert follows.sum() > 4000
    growth = (PLANTED["mthprc"] / before["mthprc"])[follows]
    assert growth.to_numpy() == pytest.approx((1 + PLANTED["mthret"][follows]).to_numpy(), rel=1e-12)
    assert (PLANTED["mthprc"] > 0).all() and (PLANTED["mthret"] >= -0.95).all()


def test_a_month_without_a_row_keeps_the_price_change_hidden_in_it():
    """Across a gap the price also holds the return of the missing month, which gets no premium."""
    ratio = {name: PanelView(panel).wide("mthprc") for name, panel in (("after", PLANTED), ("before", WORLD))}
    gross = (1 + PanelView(PLANTED).wide("mthret")) / (1 + PanelView(WORLD).wide("mthret"))
    expected = gross.fillna(1.0).cumprod().where(ratio["before"].notna())
    assert (ratio["after"] / ratio["before"]).to_numpy() == pytest.approx(expected.to_numpy(), rel=1e-12, nan_ok=True)


def test_no_return_falls_below_the_lowest_of_the_plain_world():
    huge = plant_accounts_effect(WORLD, ACCOUNTS, 1.0)
    assert huge["mthret"].min() == -0.95 and (huge["mthprc"] > 0).all()


def test_without_a_premium_nothing_changes():
    pd.testing.assert_frame_equal(plant_accounts_effect(WORLD, ACCOUNTS, 0.0), WORLD)


def test_the_input_is_left_alone():
    copy = WORLD.copy()
    plant_accounts_effect(copy, ACCOUNTS, PREMIUM)
    pd.testing.assert_frame_equal(copy, WORLD)


def test_the_effect_can_stop():
    last = 196712
    faded = plant_accounts_effect(WORLD, ACCOUNTS, PREMIUM, premium_until=last)
    early = WORLD["yyyymm"] <= last
    pd.testing.assert_frame_equal(faded[early], PLANTED[early])
    for column in ("mthret", "mthretx"):
        assert faded.loc[~early, column].to_numpy() == pytest.approx(WORLD.loc[~early, column].to_numpy(), abs=1e-12)
    assert added(PLANTED, WORLD).loc[196801].abs().max() > 0.002


@pytest.mark.parametrize("cut", [196605, 196608])
def test_nothing_later_than_the_month_before_is_used(cut):
    """Garbage in everything later: accounts, returns and prices. The returns up to the month after the cut stay."""
    later = WORLD["yyyymm"] > cut
    bad = ACCOUNTS
    for case, item in ((GROWTH, "at"), (YIELD, "ibq")):
        bad = poisoned_after(bad, load_spec(Path(case, "spec.yaml")), cut, item)
    assert not bad.annual["at"].equals(ACCOUNTS.annual["at"]) and not bad.quarterly["ibq"].equals(ACCOUNTS.quarterly["ibq"])
    other = plant_accounts_effect(WORLD, bad, PREMIUM)
    kept = WORLD["yyyymm"] <= cut + 1
    pd.testing.assert_frame_equal(other[kept], PLANTED[kept])
    assert not other["mthret"].equals(PLANTED["mthret"])

    shaken = WORLD.assign(mthret=WORLD["mthret"].mask(later, 0.3), mthprc=WORLD["mthprc"].mask(later, 7.0))
    moved = added(plant_accounts_effect(shaken, ACCOUNTS, PREMIUM), shaken).loc[: cut + 1]
    assert moved.to_numpy() == pytest.approx(added(PLANTED, WORLD).loc[: cut + 1].to_numpy(), abs=1e-12, nan_ok=True)
