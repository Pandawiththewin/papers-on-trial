import numpy as np
import pytest

from pot.stats.multiplicity import bh_adjust, by_adjust, holm_adjust, upper_p

P = [0.01, 0.04, 0.03, 0.005]


def test_upper_p_known_values():
    assert upper_p([0.0, 1.96, -1.0]) == pytest.approx([0.5, 0.0249979, 0.8413447], abs=1e-7)


def test_bh_by_hand():
    # Sorted: 0.005, 0.01, 0.03, 0.04. Times 4/rank: 0.02, 0.02, 0.04, 0.04.
    assert bh_adjust(P) == pytest.approx([0.02, 0.04, 0.04, 0.02])


def test_bh_takes_the_smaller_of_later_ranks():
    # Times 2/rank: 0.08, 0.041. The first is capped by the second.
    assert bh_adjust([0.04, 0.041]) == pytest.approx([0.041, 0.041])


def test_by_is_bh_times_the_harmonic_sum():
    # 1 + 1/2 + 1/3 + 1/4 = 25/12.
    assert by_adjust(P) == pytest.approx(np.array([0.02, 0.04, 0.04, 0.02]) * 25 / 12)


def test_holm_by_hand():
    # Sorted: 0.005 * 4, 0.01 * 3, 0.03 * 2, 0.04 * 1 = 0.02, 0.03, 0.06, 0.04; then never decreasing.
    assert holm_adjust(P) == pytest.approx([0.03, 0.06, 0.06, 0.02])


def test_adjusted_values_never_exceed_one():
    assert bh_adjust([0.9, 0.95]) == pytest.approx([0.95, 0.95])
    assert by_adjust([0.9, 0.95]) == pytest.approx([1.0, 1.0])
    assert holm_adjust([0.9, 0.95]) == pytest.approx([1.0, 1.0])


def test_empty_family():
    assert len(bh_adjust([])) == 0 and len(by_adjust([])) == 0 and len(holm_adjust([])) == 0
