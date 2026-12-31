"""How much of the original return a strategy kept, with an honest interval."""

import math
from statistics import NormalDist


def fieller_interval(a: float, se_a: float, b: float, se_b: float, level: float) -> tuple[float, float, float]:
    """The ratio a/b of two independent estimates, with its Fieller interval.

    Returns (ratio, low, high). The bounds are nan when the interval is
    unbounded, which happens when b is not clearly different from zero.
    """
    nan = float("nan")
    if b == 0 or not all(math.isfinite(v) for v in (a, se_a, b, se_b)):
        return nan, nan, nan
    z = NormalDist().inv_cdf(0.5 + level / 2.0)
    ratio = a / b
    denominator = b * b - z * z * se_b * se_b
    if denominator <= 0:
        return ratio, nan, nan
    spread = a * a * se_b**2 + b * b * se_a**2 - z * z * se_a**2 * se_b**2
    half = z * math.sqrt(max(spread, 0.0)) / denominator
    centre = a * b / denominator
    return ratio, centre - half, centre + half
