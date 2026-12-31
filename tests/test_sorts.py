import numpy as np
import pytest

from pot.portfolio.sorts import assign_quantiles


def test_six_values_into_three_groups():
    values = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    # Cut points by linear interpolation: 2.6667 and 4.3333.
    assert assign_quantiles(values, values, 3).tolist() == [1, 1, 2, 2, 3, 3]


def test_cut_points_can_come_from_a_different_set():
    values = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    # Median of [1, 2] is 1.5.
    assert assign_quantiles(values, np.array([1.0, 2.0]), 2).tolist() == [1, 2, 2, 2, 2, 2]


def test_value_on_a_cut_point_goes_to_the_lower_group():
    values = np.array([1.0, 2.0, 3.0])
    assert assign_quantiles(values, values, 2).tolist() == [1, 1, 2]


def test_empty_cut_point_set_is_rejected():
    with pytest.raises(ValueError):
        assign_quantiles(np.array([1.0]), np.array([]), 2)
