"""Sorting stocks into quantile groups."""

import numpy as np


def assign_quantiles(values: np.ndarray, breakpoint_values: np.ndarray, n_quantiles: int) -> np.ndarray:
    """Group number 1..n_quantiles for each value.

    Cut points are the k/n quantiles (linear interpolation) of
    breakpoint_values. A value equal to a cut point goes to the lower group.
    """
    if len(breakpoint_values) == 0:
        raise ValueError("no stocks to compute cut points from")
    probabilities = np.arange(1, n_quantiles) / n_quantiles
    cuts = np.quantile(breakpoint_values, probabilities)
    return np.searchsorted(cuts, values, side="left") + 1
