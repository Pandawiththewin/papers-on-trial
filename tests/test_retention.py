import math

import pytest

from pot.stats.retention import fieller_interval


def test_fieller_by_hand():
    # z = 1.644854. Denominator = 1 - z^2 * 0.01 = 0.972945. Centre = 0.5 / 0.972945 = 0.513904.
    # Half-width = z * sqrt(0.25 * 0.01 + 0.01 - z^2 * 0.0001) / 0.972945 = 0.186957.
    ratio, low, high = fieller_interval(0.5, 0.1, 1.0, 0.1, level=0.90)
    assert ratio == pytest.approx(0.5)
    assert low == pytest.approx(0.3269465, abs=1e-6)
    assert high == pytest.approx(0.7008612, abs=1e-6)


def test_interval_is_unbounded_when_the_denominator_is_weak():
    # 0.3 with standard error 0.2 is not clearly different from zero at this level.
    ratio, low, high = fieller_interval(0.15, 0.1, 0.3, 0.2, level=0.90)
    assert ratio == pytest.approx(0.5)
    assert math.isnan(low) and math.isnan(high)


def test_missing_or_zero_inputs_give_no_ratio():
    assert all(math.isnan(v) for v in fieller_interval(0.5, 0.1, 0.0, 0.1, level=0.90))
    assert all(math.isnan(v) for v in fieller_interval(float("nan"), 0.1, 1.0, 0.1, level=0.90))
