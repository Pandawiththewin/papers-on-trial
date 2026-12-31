from pot.stats.se import series_stats
from pot.synth.world import make_world
from pot.trial.runner import run_case

CASE = "cases/toy_momentum"


def test_planted_momentum_is_found():
    stats = series_stats(run_case(CASE, make_world(seed=1, premium_sd=0.01))["ret_ls"], lags=6)
    assert stats.n > 200
    assert stats.mean > 0
    assert stats.t_plain > 3


def test_nothing_is_found_where_nothing_was_planted():
    stats = series_stats(run_case(CASE, make_world(seed=1, premium_sd=0.0))["ret_ls"], lags=6)
    assert abs(stats.t_plain) < 3


def test_no_return_exists_before_a_full_signal_window():
    result = run_case(CASE, make_world(seed=1, premium_sd=0.01))
    # The world starts 196301. The signal needs months t-11..t-1, so the first signal is dated 196312
    # and the first return it can earn is 196401.
    assert result["yyyymm"].min() >= 196401
