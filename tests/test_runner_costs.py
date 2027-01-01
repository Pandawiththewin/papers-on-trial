"""The runner with trading costs: one example by hand, then made-up worlds."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pot.costs.model import card_phrases
from pot.costs.rules import load_cost_rules
from pot.costs.table import SpreadInputs, SpreadTable, build_spread_table
from pot.costs.turnover import cost_summary
from pot.stats.params import load_params
from pot.synth.daily import make_daily_quotes
from pot.synth.public_signals import make_price_level, make_public_signals
from pot.synth.world import make_world
from pot.trial.runner import charge_costs, net_series, run_case, run_case_detail
from pot.trial.sensitivity import cost_sensitivity

RULES = load_cost_rules()
NAN = np.nan
TOY = "cases/toy_momentum"
SPEC = """paper_id: by_hand
title: Six stocks by hand
kind: stock
sample: {start_year: 2001, end_year: 2001}
publication_year: 2001
signal: {name: given, sign: 1}
universe: ff_common
portfolio: {n_quantiles: 2, weighting: equal, breakpoints: all, rebalance: monthly}
rules:
  - {id: R1, text: The signal is given., source: synthetic example, basis: stated}
"""
MONTHS = [200101, 200102, 200103, 200104]
STOCKS = [1, 2, 3, 4, 5, 6]
# The case reads its signal from mthvol, so the groups are given here. Two groups, cut at the middle value.
SIGNAL = [
    [9, 8, 2, 1, NAN, NAN],  # long 1 and 2, short 3 and 4
    [9, NAN, 2, 1, 8, NAN],  # stock 5 takes the place of stock 2; the short side stays
    [9, 1, 2, NAN, NAN, 8],  # stock 5 is gone, stock 6 is long; stock 2 takes the place of stock 4 on the short side
    [NAN] * 6,
]
RET = [
    [0.00, 0.00, 0.00, 0.00, 0.00, 0.00],
    [0.12, -0.20, 0.04, -0.10, 0.00, 0.00],  # stock 1 pays a dividend of 0.02
    [0.04, 0.00, -0.02, 0.06, -0.30, 0.00],  # stock 5 is delisted in this month
    [0.01, 0.03, -0.01, 0.00, NAN, 0.05],
]
HALF = [
    [NAN] * 6,  # the first portfolio is built from cash, for free
    [0.002, 0.004, 0.003, 0.001, 0.010, NAN],
    [0.003, 0.004, 0.002, 0.005, NAN, 0.006],  # stock 5 turns into cash, so its exit needs no spread
    [NAN] * 6,  # nothing trades after the last month
]


def by_hand_panel():
    base = make_world(seed=1, n_stocks=1, n_months=24).iloc[:1]
    rows = []
    for m, month in enumerate(MONTHS):
        for s, stock in enumerate(STOCKS):
            if not np.isnan(RET[m][s]):
                rows.append(base.assign(
                    permno=stock, yyyymm=month, mthret=RET[m][s], mthvol=float(SIGNAL[m][s]), sharetype="NS", primaryexch="N",
                    mthretx=RET[m][s] - (0.02 if (month, stock) == (200102, 1) else 0.0),
                    mthdelflg="Y" if (month, stock) == (200103, 5) else "N",
                ))  # fmt: skip
    return pd.concat(rows, ignore_index=True)


@pytest.fixture
def by_hand(tmp_path):
    (tmp_path / "spec.yaml").write_text(SPEC, encoding="utf-8")
    (tmp_path / "signal.py").write_text("def compute_signal(data):\n    return data.wide('mthvol')\n", encoding="utf-8")
    panel = by_hand_panel()
    half = pd.DataFrame(HALF, index=MONTHS, columns=STOCKS)
    spreads = SpreadTable(half, half.notna().replace({True: "estimated", False: None}), {})
    return run_case_detail(tmp_path, panel), panel, spreads


def close(values):
    return pytest.approx(values, abs=1e-15)


def test_six_stocks_by_hand(by_hand):
    run, panel, spreads = by_hand
    assert run.spec.paper_id == "by_hand"
    held = run.holdings.groupby(["yyyymm", "side"])["permno"].apply(list)
    assert held[200102].to_dict() == {"long": [1, 2], "short": [3, 4]}
    assert held[200103].to_dict() == {"long": [1, 5], "short": [3, 4]}
    assert held[200104].to_dict() == {"long": [1, 6], "short": [2, 3]}
    # Before costs, every weight 0.5.
    # February: (0.12 - 0.20) / 2 - (0.04 - 0.10) / 2 = -0.04 + 0.03 = -0.01
    # March:    (0.04 - 0.30) / 2 - (-0.02 + 0.06) / 2 = -0.13 - 0.02 = -0.15
    # April:    (0.01 + 0.05) / 2 - (-0.01 + 0.03) / 2 = 0.03 - 0.01 = 0.02
    assert list(run.monthly["ret_ls"]) == close([-0.01, -0.15, 0.02])

    out = charge_costs(run, panel, spreads, RULES).monthly.set_index("yyyymm")
    # End of February, long. Stock 1 grew by 0.10 without its dividend: 0.55. Stock 2 fell to 0.40.
    #   Trades: 1 -0.05, 2 -0.40, 5 +0.50. Turnover 0.95 / 2. Cost 0.05 * 0.002 + 0.40 * 0.004 + 0.50 * 0.010.
    # End of February, short. Stock 3 is at 0.52, stock 4 at 0.45.
    #   Trades: 3 -0.02, 4 +0.05. Turnover 0.07 / 2. Cost 0.02 * 0.003 + 0.05 * 0.001.
    # End of March, long. Stock 1 is at 0.52. Stock 5 was delisted: its money is cash, no trade.
    #   Trades: 1 -0.02, 6 +0.50. Turnover 0.52 / 2. Cost 0.02 * 0.003 + 0.50 * 0.006.
    # End of March, short. Stock 3 is at 0.49, stock 4 at 0.53.
    #   Trades: 3 +0.01, 4 -0.53, 2 +0.50. Turnover 1.04 / 2. Cost 0.01 * 0.002 + 0.53 * 0.005 + 0.50 * 0.004.
    assert list(out["to_long"]) == close([0.0, 0.475, 0.26])
    assert list(out["to_short"]) == close([0.0, 0.035, 0.52])
    assert list(out["tc_long"]) == close([0.0, 0.0067, 0.00306])
    assert list(out["tc_short"]) == close([0.0, 0.00011, 0.00467])
    # Net: -0.15 - 0.00681 and 0.02 - 0.00773.
    assert list(out["ret_net"]) == close([-0.01, -0.15681, 0.01227])


def test_double_cost_by_hand(by_hand):
    run, panel, spreads = by_hand
    once, twice = (charge_costs(run, panel, spreads, RULES, scale=scale).monthly for scale in (1.0, 2.0))
    for name in ("tc_long", "tc_short"):
        assert list(twice[name]) == list(2 * once[name])
    for name in ("to_long", "to_short"):
        assert list(twice[name]) == list(once[name])
    assert list(twice["ret_net"]) == close([-0.01, -0.16362, 0.00454])


def test_the_net_series_has_the_name_the_judge_expects(by_hand):
    net = net_series(charge_costs(*by_hand, RULES))
    assert list(net.columns) == ["yyyymm", "ret_ls"]
    assert list(net["yyyymm"]) == [200102, 200103, 200104]
    assert list(net["ret_ls"]) == close([-0.01, -0.15681, 0.01227])


def test_a_delisting_flag_that_is_neither_y_nor_n_is_refused(by_hand):
    run, panel, spreads = by_hand
    panel.loc[[0, 1], "mthdelflg"] = ""
    with pytest.raises(ValueError, match="^mthdelflg is neither N nor Y in 2 rows$"):
        charge_costs(run, panel, spreads, RULES)


# Eight years around May 2001, where the quotes start.
WORLD = make_world(seed=2, n_stocks=120, n_months=96, start=199706, premium_sd=0.02)


@pytest.fixture(scope="module")
def charged():
    late = WORLD[WORLD["yyyymm"] >= RULES.quote_era_start]
    months = sorted(WORLD["yyyymm"].unique())
    inputs = SpreadInputs(make_daily_quotes(late, 21).daily, make_public_signals(WORLD, 22), make_price_level(months))
    spreads = build_spread_table(WORLD, inputs, RULES)
    run = run_case_detail(TOY, WORLD)
    return run, spreads, charge_costs(run, WORLD, spreads, RULES)


def test_the_gross_series_is_that_of_run_case(charged):
    pd.testing.assert_frame_equal(charged[0].monthly, run_case(TOY, WORLD))


def test_net_is_gross_less_cost_in_every_month_and_the_first_is_free(charged):
    run, _, result = charged
    gross, net, out = run.monthly["ret_ls"], net_series(result)["ret_ls"], result.monthly
    assert list(out["yyyymm"]) == list(run.monthly["yyyymm"])
    assert (gross - net).to_numpy() == pytest.approx((out["tc_long"] + out["tc_short"]).to_numpy(), abs=1e-15)
    assert net[0] == gross[0]
    assert (net[1:] < gross[1:]).all()
    assert net.mean() < gross.mean()
    assert result.n_missing_price_ret == 0


def test_a_cost_is_paid_at_the_spread_of_the_month_before(charged):
    _, spreads, result = charged
    trades = result.trades
    expected = [spreads.half.loc[month, stock] for month, stock in zip(trades["trade_month"], trades["permno"])]
    assert list(trades["half_spread"]) == expected
    following = {month: later for month, later in zip(result.monthly["yyyymm"], result.monthly["yyyymm"][1:])}
    assert list(trades["yyyymm"]) == [following[month] for month in trades["trade_month"]]


def test_no_delisted_stock_is_sold(charged):
    trades = charged[2].trades
    gone = WORLD.loc[WORLD["mthdelflg"] == "Y", ["yyyymm", "permno"]]
    held = charged[0].holdings.merge(gone, on=["yyyymm", "permno"])
    assert len(held) > 0  # some were held in the month they left
    assert len(trades.merge(held, left_on=["trade_month", "side", "permno"], right_on=["yyyymm", "side", "permno"])) == 0


def test_all_four_sources_add_up_and_the_spread_paid_is_plausible(charged):
    _, spreads, result = charged
    shares = card_phrases(result.trades, spreads.source)
    assert sum(shares.values()) == pytest.approx(1.0)
    assert min(shares[name] for name in ("from closing quotes", "estimated from prices and volume")) > 0.1
    assert 0.002 < cost_summary(result.monthly)["avg_spread_paid"] < 0.10


RANK = {"Still works": 3, "Still works (weaker)": 2, "Faded": 1, "Too early to tell": 1, "No profit after costs": 0}


@pytest.mark.parametrize("premium_sd,premium_until", [(0.02, None), (0.02, 197512), (0.007, None)])
def test_double_cost_never_gives_a_better_label_than_half_cost(premium_sd, premium_until):
    # 456 months from 196301 end in 200012, before the quotes start.
    world = make_world(seed=3, n_stocks=100, n_months=456, premium_sd=premium_sd, premium_until=premium_until)
    inputs = SpreadInputs(None, make_public_signals(world, 4), make_price_level(sorted(world["yyyymm"].unique())))
    spreads = build_spread_table(world, inputs, RULES)
    run = run_case_detail(TOY, world)
    result = cost_sensitivity(
        run.spec, run.monthly, lambda scale: net_series(charge_costs(run, world, spreads, RULES, scale)), load_params()
    )
    assert RANK[result.labels[2.0]] <= RANK[result.labels[1.0]] <= RANK[result.labels[0.5]]


def test_a_stock_that_leaves_the_universe_while_held_still_has_a_spread(tmp_path):
    """Formed each June and held a year: a stock that stops being eligible in between is still traded every month."""
    spec = (Path(TOY) / "spec.yaml").read_text(encoding="utf-8")
    assert "  rebalance: monthly" in spec
    (tmp_path / "spec.yaml").write_text(
        spec.replace("  rebalance: monthly", "  formation_months: [6]\n  holding_months: 12"), encoding="utf-8")
    (tmp_path / "signal.py").write_text((Path(TOY) / "signal.py").read_text(encoding="utf-8"), encoding="utf-8")
    panel = WORLD.copy()
    gone = (panel["permno"] % 5 == 0) & panel["yyyymm"].between(199901, 199912)
    panel.loc[gone, "primaryexch"] = "X"  # listed somewhere the universe does not take
    months = sorted(panel["yyyymm"].unique())
    late = panel[panel["yyyymm"] >= RULES.quote_era_start]
    inputs = SpreadInputs(make_daily_quotes(late, 21).daily, make_public_signals(panel, 22), make_price_level(months))
    run = run_case_detail(tmp_path, panel)
    held = run.holdings[run.holdings["yyyymm"].between(199902, 199906)]
    assert (held["permno"] % 5 == 0).any()  # some of them were picked in June 1998 and are still held
    result = charge_costs(run, panel, build_spread_table(panel, inputs, RULES), RULES)
    sold = result.trades[(result.trades["permno"] % 5 == 0) & result.trades["trade_month"].between(199901, 199912)]
    assert len(sold) and sold["half_spread"].notna().all()  # traded while not eligible, and each trade has its spread
    assert result.monthly["ret_net"].notna().all()
