"""The spec's portfolio settings reach the engine: a small panel by hand, then a made-up world."""

import numpy as np
import pandas as pd
import pytest

from pot.data.months import month_index
from pot.synth.world import make_world
from pot.trial.runner import run_case, run_case_detail
from pot.vault.release import _check_engine, month_reasons
from pot.vault.rules import load_rules

HEAD = """paper_id: by_hand
title: Portfolios by hand
kind: stock
sample: {start_year: 2001, end_year: 2001}
publication_year: 2001
signal: {name: given, sign: 1}
rules:
  - {id: R1, text: The signal is given., source: synthetic example, basis: stated}
"""
SCORES = """portfolio: {sort: thresholds, long: {at_least: 5}, short: {at_most: 4}, weighting: equal,
  formation_months: [1], holding_months: 12}
"""
GIVEN = "def compute_signal(data):\n    return data.wide('mthvol')\n"
MOMENTUM = """from pot.api import cumulative_return


def compute_signal(data):
    return cumulative_return(data, first_lag=11, last_lag=1)
"""


def write_case(folder, *sections, signal=GIVEN):
    (folder / "spec.yaml").write_text(HEAD + "".join(sections), encoding="utf-8")
    (folder / "signal.py").write_text(signal, encoding="utf-8")
    return folder


# Stock: signal, then industry code, price and exchange in January, then the same from February on.
STOCKS = {
    1: (9, (3571, 20.0, "N"), (6021, 20.0, "N")),  # becomes financial
    2: (9, (3571, -20.0, "A"), (3571, 2.0, "Q")),  # becomes cheap and changes exchange
    3: (1, (3571, 5.0, "N"), (6021, 1.0, "Q")),
    4: (1, (3571, 20.0, "A"), (3571, 20.0, "A")),
    5: (9, (6021, 20.0, "N"), (3571, 20.0, "N")),  # financial in January only
    6: (9, (3571, 4.0, "N"), (3571, 20.0, "N")),  # cheap in January only
    7: (9, (3571, 20.0, "Q"), (3571, 20.0, "N")),  # on NASDAQ in January only
}
MONTHS = [200101, 200102, 200103, 200104, 200105]


def small_panel():
    base = make_world(seed=1, n_stocks=1, n_months=24).iloc[:1].assign(sharetype="NS", mthdelflg="N", mthret=0.01)
    rows = []
    for stock, (signal, january, later) in STOCKS.items():
        for month in MONTHS:
            code, price, exchange = january if month == MONTHS[0] else later
            rows.append(base.assign(
                permno=stock, yyyymm=month, mthvol=float(signal), siccd=code, mthprc=price, primaryexch=exchange))  # fmt: skip
    return pd.concat(rows, ignore_index=True)


@pytest.mark.parametrize(
    "universe,long",
    [
        ("ff_common", [1, 2, 5, 6, 7]),
        ("{base: ff_common}", [1, 2, 5, 6, 7]),
        ("{base: ff_common, exclude_financials: true}", [1, 2, 6, 7]),
        ("{base: ff_common, min_price: 5.0}", [1, 2, 5, 7]),
        ("{base: ff_common, exchanges: [N, A]}", [1, 2, 5, 6]),
        ("{base: ff_common, exchanges: [N, A], exclude_financials: true, min_price: 5.0}", [1, 2]),
    ],
)
def test_the_universe_is_judged_in_the_formation_month(tmp_path, universe, long):
    run = run_case_detail(write_case(tmp_path, f"universe: {universe}\n", SCORES), small_panel())
    held = run.holdings.groupby(["yyyymm", "side"])["permno"].apply(list).to_dict()
    # Formed in January and held for a year, here February to May. What a stock becomes later changes nothing.
    expected = {(month, side): stocks for month in MONTHS[1:] for side, stocks in (("long", long), ("short", [3, 4]))}
    assert held == expected


def test_the_sides_of_a_spec_with_thresholds_by_hand(tmp_path):
    panel = small_panel()
    panel["mthret"] = panel["permno"] / 100.0
    monthly = run_case(write_case(tmp_path, "universe: ff_common\n", SCORES), panel)
    # Long: (1 + 2 + 5 + 6 + 7) / 5 = 4.2 percent. Short: 3.5 percent.
    assert list(monthly["ret_ls"]) == pytest.approx([0.007] * 4)


def momentum_case(folder, holding):
    portfolio = f"portfolio: {{n_quantiles: 3, weighting: value, breakpoints: nyse, {holding}}}\n"
    return write_case(folder, "universe: {base: ff_common, exclude_financials: true}\n", portfolio, signal=MOMENTUM)


@pytest.fixture(scope="module")
def world():
    return make_world(seed=1, premium_sd=0.01)


def test_a_portfolio_formed_each_june_fills_every_month_from_july_on(tmp_path, world):
    monthly = run_case(momentum_case(tmp_path, "formation_months: [6], holding_months: 12"), world)
    # The signal needs eleven earlier months, so June 1964 is the first formation month.
    assert monthly["yyyymm"].iloc[0] == 196407
    assert (np.diff([month_index(month) for month in monthly["yyyymm"]]) == 1).all()
    assert monthly["yyyymm"].iloc[-1] == world["yyyymm"].max()


def test_six_month_cohorts_are_the_average_of_six_single_strategies(tmp_path, world):
    monthly = run_case(momentum_case(tmp_path, "formation_months: all, holding_months: 6"), world).set_index("yyyymm")
    # Cohorts formed in January and July alone give the strategy of one "slot"; the six slots never overlap in time.
    slots = []
    for first in range(1, 7):
        holding = f"formation_months: [{first}, {first + 6}], holding_months: 6"
        slots.append(run_case(momentum_case(tmp_path, holding), world).set_index("yyyymm")["ret_ls"])
    mean = pd.concat(slots, axis=1).mean(axis=1)
    pd.testing.assert_series_equal(monthly["ret_ls"], mean, check_names=False, rtol=1e-12)


def test_the_release_gate_accepts_combined_holdings(tmp_path, world):
    run = run_case_detail(momentum_case(tmp_path, "formation_months: all, holding_months: 6"), world)
    _check_engine(run.monthly, run.holdings)
    month_reasons(run.holdings, load_rules("protocol/release_rules.yaml"))
