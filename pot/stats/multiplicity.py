"""Adjusting p-values for testing many strategies at once."""

import math

import numpy as np

_erfc = np.vectorize(math.erfc, otypes=[float])


def upper_p(z) -> np.ndarray:
    """One-sided p-value of a z-statistic: the chance of a value this high by luck."""
    return 0.5 * _erfc(np.asarray(z, dtype=float) / math.sqrt(2.0))


def bh_adjust(p) -> np.ndarray:
    """Benjamini-Hochberg adjusted p-values. Rejecting those at or below q keeps the
    expected share of false discoveries among the rejections at or below q."""
    p = np.asarray(p, dtype=float)
    m = len(p)
    if m == 0:
        return p.copy()
    order = np.argsort(p)
    scaled = p[order] * m / np.arange(1, m + 1)
    scaled = np.minimum.accumulate(scaled[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.minimum(scaled, 1.0)
    return out


def by_adjust(p) -> np.ndarray:
    """Benjamini-Yekutieli adjusted p-values: Benjamini-Hochberg made valid under any dependence."""
    p = np.asarray(p, dtype=float)
    m = len(p)
    if m == 0:
        return p.copy()
    harmonic = float(np.sum(1.0 / np.arange(1, m + 1)))
    return np.minimum(bh_adjust(p) * harmonic, 1.0)


def holm_adjust(p) -> np.ndarray:
    """Holm adjusted p-values: controls the chance of even one false rejection."""
    p = np.asarray(p, dtype=float)
    m = len(p)
    out = np.empty(m)
    running = 0.0
    for rank, i in enumerate(np.argsort(p)):
        running = max(running, min(1.0, (m - rank) * p[i]))
        out[i] = running
    return out
