"""Basic statistics of a return series."""

import math

import numpy as np


def mean_tstat(values) -> tuple[float, float, int]:
    """Mean, plain t-statistic (mean over standard error) and count, ignoring missing values."""
    data = np.asarray(values, dtype=float)
    data = data[~np.isnan(data)]
    n = len(data)
    mean = float(data.mean())
    t = mean / (float(data.std(ddof=1)) / math.sqrt(n))
    return mean, t, n
