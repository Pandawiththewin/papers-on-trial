"""Mean, standard errors and t-statistics of a monthly return series."""

import math
from dataclasses import dataclass

import numpy as np


def plain_se(x) -> float:
    """Standard error of the mean, assuming no autocorrelation."""
    x = np.asarray(x, dtype=float)
    return float(x.std(ddof=1)) / math.sqrt(len(x))


def newey_west_se(x, lags: int) -> float:
    """Standard error of the mean allowing for autocorrelation (Bartlett weights)."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    d = x - x.mean()
    long_run_variance = float(d @ d) / n
    for j in range(1, min(lags, n - 1) + 1):
        weight = 1.0 - j / (lags + 1.0)
        long_run_variance += 2.0 * weight * float(d[j:] @ d[:-j]) / n
    return math.sqrt(max(long_run_variance, 0.0) / n)


def robust_se(x, lags: int) -> float:
    """The project's standard error: the larger of the plain and the Newey-West one.

    The autocorrelation correction is never allowed to shrink a standard error.
    """
    return max(plain_se(x), newey_west_se(x, lags))


@dataclass(frozen=True)
class SeriesStats:
    n: int
    mean: float
    se_plain: float
    se_robust: float
    t_plain: float  # mean / se_plain: the yardstick papers use, for the reproduction gates only
    t_robust: float  # mean / se_robust: for every test and interval


def series_stats(values, lags: int) -> SeriesStats:
    """Statistics of a return series. Missing months are dropped, never filled."""
    x = np.asarray(values, dtype=float)
    x = x[~np.isnan(x)]
    n = len(x)
    nan = float("nan")
    if n < 2:
        return SeriesStats(n, float(x[0]) if n else nan, nan, nan, nan, nan)
    mean = float(x.mean())
    se_plain = plain_se(x)
    se_robust = max(se_plain, newey_west_se(x, lags))
    t_plain = mean / se_plain if se_plain > 0 else nan
    t_robust = mean / se_robust if se_robust > 0 else nan
    return SeriesStats(n, mean, se_plain, se_robust, t_plain, t_robust)
