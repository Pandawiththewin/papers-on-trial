"""The pooled result: the average return across all strategies in each window.

Single strategies are noisy, so this is the project's firm statement: how large
the average return was in the papers' own years, in the gap before publication,
and after publication. Intervals come from reshuffling calendar months in blocks,
which keeps the correlation between strategies.
"""

from dataclasses import dataclass

import numpy as np

from pot.stats.bootstrap import sb_index


def pooled_mean(returns: np.ndarray, mask: np.ndarray) -> float:
    """Average over strategies of each strategy's mean return over its masked months.

    Every strategy with at least one such month counts equally. nan if none has any.
    """
    count = mask.sum(axis=0)
    total = np.where(mask, returns, 0.0).sum(axis=0)
    has_months = count > 0
    if not has_months.any():
        return float("nan")
    return float((total[has_months] / count[has_months]).mean())


@dataclass(frozen=True)
class Estimate:
    value: float
    low: float
    high: float


@dataclass(frozen=True)
class PooledDecay:
    in_sample: Estimate
    gap: Estimate
    post_pub: Estimate
    retention: Estimate  # pooled post-publication mean divided by pooled own-years mean


def pooled_decay(returns, mask_is, mask_gap, mask_pp, draws: int, mean_block: float, seed: int, level: float) -> PooledDecay:
    """Pooled means in the three windows and the share retained, with bootstrap intervals.

    returns: months by strategies, one row per calendar month. Each mask is true where
    a month is in that strategy's window and has a return.
    """
    returns = np.asarray(returns, dtype=float)
    masks = (mask_is, mask_gap, mask_pp)

    def measures(r, ms):
        own, gap, post = (pooled_mean(r, m) for m in ms)
        return own, gap, post, post / own if own else float("nan")

    observed = measures(returns, masks)
    rng = np.random.default_rng(seed)
    resampled = np.empty((draws, 4))
    for b in range(draws):
        index = sb_index(len(returns), mean_block, rng)
        resampled[b] = measures(returns[index], [m[index] for m in masks])
    tail = (1.0 - level) / 2.0
    low, high = np.nanquantile(resampled, [tail, 1.0 - tail], axis=0)
    return PooledDecay(*(Estimate(float(v), float(lo), float(hi)) for v, lo, hi in zip(observed, low, high)))
