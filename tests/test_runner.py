import pytest

from pot.trial.runner import run_case
from pot.stats.basic import mean_tstat
from pot.synth.world import make_world

CASE = "cases/toy_momentum"


def test_mean_tstat_by_hand():
    mean, t, n = mean_tstat([0.01, 0.03])
    # Mean 0.02, sample standard deviation 0.014142, standard error 0.01.
    assert (mean, n) == (pytest.approx(0.02), 2)
    assert t == pytest.approx(2.0)


def test_planted_momentum_is_found():
    result = run_case(CASE, make_world(seed=1, premium_sd=0.01))
    mean, t, n = mean_tstat(result["ret_ls"])
    assert n > 200
    assert mean > 0
    assert t > 3


def test_nothing_is_found_where_nothing_was_planted():
    result = run_case(CASE, make_world(seed=1, premium_sd=0.0))
    _, t, _ = mean_tstat(result["ret_ls"])
    assert abs(t) < 3


def test_no_return_exists_before_a_full_signal_window():
    result = run_case(CASE, make_world(seed=1, premium_sd=0.01))
    # The world starts 196301. The signal needs months t-11..t-1, so the first signal is dated 196312
    # and the first return it can earn is 196401.
    assert result["yyyymm"].min() >= 196401
