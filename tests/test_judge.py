import math

import pandas as pd
import pytest

from pot.stats.params import load_params
from pot.stats.verdict import FADED, NEVER_WORKED, STILL_WORKS, judge, label
from pot.synth.world import make_world
from pot.trial.judge import strategy_stats
from pot.trial.runner import run_case
from pot.trial.spec import load_spec

CASE = "cases/toy_momentum"
SPEC = load_spec(CASE + "/spec.yaml")  # own years 1965-1975, published 1976
PARAMS = load_params()

MONTHS = [196412, 196501, 196502, 197601, 197701, 197702, 197703]
GROSS = pd.DataFrame({"yyyymm": MONTHS, "ret_ls": [9.0, 0.01, 0.03, 9.0, 0.02, 0.04, 0.06]})
NET = pd.DataFrame({"yyyymm": MONTHS, "ret_ls": [9.0, 0.005, 0.025, 9.0, 0.015, 0.035, 0.055]})


def test_each_number_comes_from_the_right_window_and_series():
    stats = strategy_stats(SPEC, GROSS, NET, PARAMS)
    assert stats.basis == "net"
    # Own years, before costs: 0.01 and 0.03. Mean 0.02, standard error 0.01.
    assert stats.t_gate_gross == pytest.approx(2.0)
    # Own years, after costs: 0.005 and 0.025. Mean 0.015, standard error 0.01.
    assert stats.t_gate_net == pytest.approx(1.5)
    assert stats.mean_is == pytest.approx(0.015)
    assert stats.se_is == pytest.approx(0.01)
    # After publication, after costs: 0.015, 0.035, 0.055. The 9.0 months (before the sample, and the gap) are never used.
    assert stats.mean_pp == pytest.approx(0.035)
    assert stats.se_pp == pytest.approx(0.02 / math.sqrt(3))
    assert stats.n_pp == 3


def test_without_a_cost_series_the_strategy_is_judged_before_costs():
    stats = strategy_stats(SPEC, GROSS, None, PARAMS)
    assert stats.basis == "gross"
    assert math.isnan(stats.t_gate_net)
    assert stats.mean_is == pytest.approx(0.02)
    assert stats.mean_pp == pytest.approx(0.04)


def verdict_in(world):
    (verdict,) = judge([strategy_stats(SPEC, run_case(CASE, world), None, PARAMS)], PARAMS)
    return verdict


def test_an_effect_that_lasts_is_judged_still_works():
    verdict = verdict_in(make_world(seed=1, n_months=600, premium_sd=0.02))
    assert verdict.outcome == STILL_WORKS
    assert label(verdict).startswith("Still works")


def test_an_effect_that_stops_at_the_end_of_the_sample_is_judged_faded():
    verdict = verdict_in(make_world(seed=1, n_months=600, premium_sd=0.02, premium_until=197512))
    assert verdict.outcome == FADED
    assert label(verdict) == "Faded (before costs)"


def test_no_effect_is_judged_never_worked():
    verdict = verdict_in(make_world(seed=1, n_months=600, premium_sd=0.0))
    assert verdict.outcome == NEVER_WORKED
