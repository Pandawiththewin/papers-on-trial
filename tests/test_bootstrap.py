import numpy as np
import pytest

from pot.stats.bootstrap import _draws, ragged_stats, romano_wolf_decline, romano_wolf_still_works, rw_adjust, sb_index
from pot.stats.se import series_stats


def test_sb_index_is_reproducible_and_in_range():
    a = sb_index(500, 12, np.random.default_rng(3))
    b = sb_index(500, 12, np.random.default_rng(3))
    assert (a == b).all()
    assert len(a) == 500 and a.min() >= 0 and a.max() < 500


def test_sb_index_mostly_continues_with_the_next_month():
    index = sb_index(20000, 12, np.random.default_rng(4))
    continues = (index[1:] == (index[:-1] + 1) % 20000).mean()
    assert continues == pytest.approx(11 / 12, abs=0.01)


def test_ragged_stats_match_the_one_series_formulas():
    rng = np.random.default_rng(5)
    returns = rng.normal(0.01, 0.05, (80, 4))
    mask = rng.random((80, 4)) < 0.7
    returns[~mask] = np.nan
    mean, se = ragged_stats(returns, mask, lags=6)
    for k in range(4):
        expected = series_stats(returns[mask[:, k], k], lags=6)
        assert mean[k] == pytest.approx(expected.mean)
        assert se[k] == pytest.approx(expected.se_robust)


def test_rw_adjust_by_hand():
    observed = np.array([3.0, 1.0])
    resampled = np.array([[0.5, 2.0], [3.5, 0.2], [1.0, 0.9], [-1.0, 1.5]])
    # Strongest first (3.0): the larger of each row is 2.0, 3.5, 1.0, 1.5; one reaches 3.0, so p = 2/5.
    # Then 1.0 against its own column 2.0, 0.2, 0.9, 1.5: two reach 1.0, so p = 3/5.
    assert rw_adjust(observed, resampled) == pytest.approx([0.4, 0.6])
    assert rw_adjust(observed[::-1], resampled[:, ::-1]) == pytest.approx([0.6, 0.4])


def test_rw_adjusted_values_never_fall_down_the_ranking():
    observed = np.array([2.0, 1.9])
    resampled = np.array([[2.5, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]])
    # First: p = 2/5. Second alone would be 1/5, but it cannot rank below the first.
    assert rw_adjust(observed, resampled) == pytest.approx([0.4, 0.4])


def six_strategies():
    rng = np.random.default_rng(6)
    returns = rng.normal(0.0, 1.0, (480, 6))
    mask_is = np.zeros((480, 6), dtype=bool)
    mask_is[:200] = True
    mask_pp = np.zeros((480, 6), dtype=bool)
    mask_pp[240:] = True
    return returns, mask_is, mask_pp


def test_still_works_check_finds_the_one_real_effect():
    returns, _, mask_pp = six_strategies()
    returns[:, 0] += 0.5
    adjusted = romano_wolf_still_works(returns, mask_pp, lags=6, draws=500, mean_block=12, min_months=24, seed=1)
    assert adjusted[0] <= 0.01
    assert adjusted[1:].min() > 0.05


def test_decline_check_finds_the_one_real_fall():
    returns, mask_is, mask_pp = six_strategies()
    returns[:200, 0] += 0.6
    adjusted = romano_wolf_decline(returns, mask_is, mask_pp, lags=6, draws=500, mean_block=12, min_months=24, seed=1)
    assert adjusted[0] <= 0.01
    assert adjusted[1:].min() > 0.05


def test_same_seed_gives_the_same_answer():
    returns, _, mask_pp = six_strategies()
    a = romano_wolf_still_works(returns, mask_pp, lags=6, draws=200, mean_block=12, min_months=24, seed=9)
    b = romano_wolf_still_works(returns, mask_pp, lags=6, draws=200, mean_block=12, min_months=24, seed=9)
    assert (a == b).all()


def test_a_window_too_short_to_resample_is_an_error():
    returns, _, mask_pp = six_strategies()
    mask_pp[:] = False
    mask_pp[470:] = True
    with pytest.raises(ValueError):
        romano_wolf_still_works(returns, mask_pp, lags=6, draws=50, mean_block=12, min_months=24, seed=1)


def test_running_out_of_usable_draws_is_an_error():
    # Twelve strategies, each with its own 24-month window. A draw must keep at least 24 months
    # for every one of them at once, which almost never happens.
    mask = np.zeros((480, 12), dtype=bool)
    for k in range(12):
        mask[40 * k : 40 * k + 24, k] = True
    with pytest.raises(RuntimeError):
        list(_draws([mask], draws=50, mean_block=12, min_months=24, seed=1))
