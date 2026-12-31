import math

import numpy as np
import pytest

from pot.stats.se import newey_west_se, plain_se, robust_se, series_stats


def test_plain_se_by_hand():
    # Mean 0.02, sample standard deviation 0.014142, divided by root 2.
    assert plain_se([0.01, 0.03]) == pytest.approx(0.01)


def test_newey_west_by_hand_with_negative_autocorrelation():
    # Mean 0. Autocovariances: g0 = 1, g1 = -3/4, g2 = 2/4, g3 = -1/4.
    # Long-run variance = 1 + 2 * (6/7 * -3/4 + 5/7 * 2/4 + 4/7 * -1/4) = 1/7.
    x = [1.0, -1.0, 1.0, -1.0]
    assert newey_west_se(x, lags=6) == pytest.approx(math.sqrt(1 / 7 / 4))
    # The plain standard error is larger, so the robust one equals it.
    assert robust_se(x, lags=6) == pytest.approx(plain_se(x))
    assert plain_se(x) == pytest.approx(0.5773502692)


def test_newey_west_by_hand_with_positive_autocorrelation():
    # Mean 0. g0 = 1, g1 = 5/8. With one lag: 1 + 2 * 1/2 * 5/8 = 1.625.
    x = [1.0, 1.0, 1.0, 1.0, -1.0, -1.0, -1.0, -1.0]
    assert newey_west_se(x, lags=1) == pytest.approx(math.sqrt(1.625 / 8))
    assert plain_se(x) == pytest.approx(math.sqrt(1 / 7))
    assert robust_se(x, lags=1) == pytest.approx(0.4506939094)


def test_series_stats_drops_missing_months():
    stats = series_stats([0.01, float("nan"), 0.03], lags=6)
    assert stats.n == 2
    assert stats.mean == pytest.approx(0.02)
    assert stats.se_plain == pytest.approx(0.01)
    assert stats.se_robust == pytest.approx(0.01)
    assert stats.t_plain == pytest.approx(2.0)
    assert stats.t_robust == pytest.approx(2.0)


def test_series_stats_with_too_few_months():
    empty = series_stats([], lags=6)
    assert empty.n == 0 and math.isnan(empty.mean) and math.isnan(empty.t_robust)
    one = series_stats([0.05], lags=6)
    assert one.n == 1 and one.mean == pytest.approx(0.05) and math.isnan(one.se_plain)


def test_constant_series_has_no_t_statistic():
    stats = series_stats([0.01] * 5, lags=6)
    assert stats.mean == pytest.approx(0.01)
    assert math.isnan(stats.t_plain) and math.isnan(stats.t_robust)


def test_robust_t_rejects_a_true_zero_about_five_percent_of_the_time():
    rng = np.random.default_rng(11)
    rejections = sum(series_stats(rng.normal(0.0, 1.0, 240), lags=6).t_robust > 1.6449 for _ in range(2000))
    assert 0.03 <= rejections / 2000 <= 0.07
