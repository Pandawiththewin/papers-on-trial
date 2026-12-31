import numpy as np
import pytest

from pot.stats.pooled import pooled_decay, pooled_mean


def test_pooled_mean_by_hand():
    returns = np.array([[1.0, 10.0, 7.0], [3.0, 20.0, 7.0], [5.0, np.nan, 7.0]])
    mask = np.array([[True, True, False], [True, False, False], [False, False, False]])
    # Strategy 0: (1 + 3) / 2 = 2. Strategy 1: 10. Strategy 2 has no months and is left out.
    assert pooled_mean(returns, mask) == pytest.approx(6.0)


def test_pooled_mean_with_no_months_at_all():
    assert np.isnan(pooled_mean(np.ones((3, 2)), np.zeros((3, 2), dtype=bool)))


def test_pooled_decay_recovers_a_known_fall():
    rng = np.random.default_rng(8)
    returns = rng.normal(0.0, 1.0, (480, 20))
    returns[:200] += 1.0
    returns[200:240] += 0.6
    returns[240:] += 0.5
    mask_is = np.zeros((480, 20), dtype=bool)
    mask_is[:200] = True
    mask_gap = np.zeros((480, 20), dtype=bool)
    mask_gap[200:240] = True
    mask_pp = np.zeros((480, 20), dtype=bool)
    mask_pp[240:] = True
    result = pooled_decay(returns, mask_is, mask_gap, mask_pp, draws=500, mean_block=12, seed=1, level=0.90)
    assert result.in_sample.value == pytest.approx(1.0, abs=0.06)
    assert result.gap.value == pytest.approx(0.6, abs=0.12)
    assert result.post_pub.value == pytest.approx(0.5, abs=0.06)
    assert result.retention.value == pytest.approx(0.5, abs=0.06)
    for estimate in (result.in_sample, result.gap, result.post_pub, result.retention):
        assert estimate.low < estimate.value < estimate.high
    assert result.retention.high - result.retention.low < 0.15
    assert result.retention.high < 1.0, "the fall is clear: the whole interval is below 1"
