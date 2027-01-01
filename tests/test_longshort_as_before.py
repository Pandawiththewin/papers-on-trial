"""Forming every month and holding one month gives the numbers it gave before longer holding periods existed."""

import hashlib
from functools import cache

import old_engine
import pandas as pd
import pytest

from pot.data.universe import universe_ff
from pot.data.view import PanelView
from pot.portfolio.longshort import SortSettings, long_short_detail
from pot.synth.world import make_world
from pot.trial.runner import case_signal, run_case_detail

TOY = "cases/toy_momentum"


@cache
def world():
    return make_world(seed=1, premium_sd=0.01)


@cache
def engine_inputs():
    panel = world()
    view = PanelView(panel)
    ret = view.wide("mthret")
    return {
        "signal": case_signal(TOY, panel).reindex(index=view.months, columns=ret.columns),
        "ret": ret,
        "me": view.wide("mthprc") * view.wide("shrout") / 1000.0,
        "eligible": view.wide_flag(universe_ff(panel)),
        "nyse": view.wide_flag(panel["primaryexch"] == "N"),
    }


def fingerprint(table):
    return hashlib.sha256(table.to_csv(index=False, lineterminator="\n", float_format="%.12g").encode()).hexdigest()


def assert_identical(new, old):
    pd.testing.assert_frame_equal(new, old, check_exact=True)


def test_a_full_run_is_pinned():
    # Read from the engine before it knew any other way to form portfolios.
    run = run_case_detail(TOY, world())
    assert (len(run.monthly), len(run.holdings)) == (228, 31331)
    assert fingerprint(run.monthly) == "af95c2bea9b3b40262447cc71e061590c7fa0976866bea74d086141f02924e57"
    assert fingerprint(run.holdings) == "20dace62f740c53e16af34180a40ad73b3aee6d1ebec6daf309bba3ea58c5a7d"


def test_the_toy_run_equals_the_old_engine_to_the_last_bit():
    old = old_engine.long_short_detail(**engine_inputs(), settings=old_engine.SortSettings(3, "equal", "all", 1))
    run = run_case_detail(TOY, world())
    assert_identical(run.monthly, old[0])
    assert_identical(run.holdings, old[1])


@pytest.mark.parametrize("n_quantiles,min_stocks", [(3, 1), (10, 20)])
@pytest.mark.parametrize("weighting", ["equal", "value"])
@pytest.mark.parametrize("breakpoints", ["all", "nyse"])
@pytest.mark.parametrize("sign", [1, -1])
def test_every_monthly_sort_equals_the_old_engine_to_the_last_bit(n_quantiles, min_stocks, weighting, breakpoints, sign):
    options = (n_quantiles, weighting, breakpoints, sign, min_stocks)
    old = old_engine.long_short_detail(**engine_inputs(), settings=old_engine.SortSettings(*options))
    new = long_short_detail(**engine_inputs(), settings=SortSettings(*options))
    assert 0 < len(old[0])
    assert_identical(new[0], old[0])
    assert_identical(new[1], old[1])
