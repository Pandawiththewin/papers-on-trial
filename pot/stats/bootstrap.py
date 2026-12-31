"""Bootstrap check of the verdicts: the Romano-Wolf step-down over calendar months.

History is reshuffled in blocks of months, keeping every strategy's return for the
same month together, so the correlation between strategies is preserved. A label is
"robust" when the strategy's statistic beats what the luckiest of all strategies
reaches by chance. This controls the chance of even one false robust label.

It makes no assumption about how strategies are correlated with each other. It does
assume monthly returns are stationary and only weakly dependent over time.
"""

import numpy as np


def sb_index(n_months: int, mean_block: float, rng: np.random.Generator) -> np.ndarray:
    """Month positions for one stationary-bootstrap draw.

    Start at a random month; continue with the next month with probability
    1 - 1/mean_block, otherwise jump to a new random month. Wraps at the end.
    """
    new_block = rng.random(n_months) < 1.0 / mean_block
    new_block[0] = True
    starts = np.where(new_block, rng.integers(0, n_months, n_months), 0)
    position = np.arange(n_months)
    block_start = np.maximum.accumulate(np.where(new_block, position, 0))
    return (starts[block_start] + (position - block_start)) % n_months


def ragged_stats(returns: np.ndarray, mask: np.ndarray, lags: int) -> tuple[np.ndarray, np.ndarray]:
    """Mean and robust standard error of each column over the rows where mask is true.

    The same numbers as pot.stats.se.series_stats gives column by column, computed
    for all columns at once. Rows outside the mask are dropped and the rest are
    treated as consecutive.
    """
    order = np.argsort(~mask, axis=0, kind="stable")
    y = np.take_along_axis(np.where(mask, returns, 0.0), order, axis=0)
    m = np.take_along_axis(mask, order, axis=0)
    n = m.sum(axis=0).astype(float)
    mean = y.sum(axis=0) / n
    d = np.where(m, y - mean, 0.0)
    sum_squares = (d * d).sum(axis=0)
    long_run_variance = sum_squares / n
    for j in range(1, min(lags, len(d) - 1) + 1):
        long_run_variance = long_run_variance + 2.0 * (1.0 - j / (lags + 1.0)) * (d[j:] * d[:-j]).sum(axis=0) / n
    se_newey_west = np.sqrt(np.maximum(long_run_variance, 0.0) / n)
    se_plain = np.sqrt(sum_squares / (n - 1.0) / n)
    return mean, np.maximum(se_newey_west, se_plain)


def rw_adjust(observed: np.ndarray, resampled: np.ndarray) -> np.ndarray:
    """Romano-Wolf step-down adjusted p-values.

    observed: one statistic per strategy. resampled: draws by strategies, each
    centred so that the true effect is zero.
    """
    observed = np.asarray(observed, dtype=float)
    n_draws = resampled.shape[0]
    order = np.argsort(-observed)
    running_max = np.maximum.accumulate(resampled[:, order][:, ::-1], axis=1)[:, ::-1]
    adjusted = np.empty(len(observed))
    previous = 0.0
    for rank, strategy in enumerate(order):
        p = (np.sum(running_max[:, rank] >= observed[strategy]) + 1) / (n_draws + 1)
        previous = max(previous, p)
        adjusted[strategy] = previous
    return adjusted


def _draws(masks, draws: int, mean_block: float, min_months: int, seed: int):
    """Yield month positions for each draw. A draw that leaves any strategy with fewer
    than min_months in any window is thrown away and drawn again."""
    if any((mask.sum(axis=0) < min_months).any() for mask in masks):
        raise ValueError("a strategy has fewer months in a window than the bootstrap minimum")
    rng = np.random.default_rng(seed)
    n_months = masks[0].shape[0]
    made = 0
    for _ in range(20 * draws):
        index = sb_index(n_months, mean_block, rng)
        if all((mask[index].sum(axis=0) >= min_months).all() for mask in masks):
            yield index
            made += 1
            if made == draws:
                return
    raise RuntimeError("the bootstrap could not find enough usable draws; a window is too short")


def romano_wolf_still_works(returns, mask_pp, lags: int, draws: int, mean_block: float, min_months: int, seed: int) -> np.ndarray:
    """Adjusted p-values for "the post-publication mean is positive", one per column.

    returns: months by strategies, one row per calendar month. mask_pp: true where
    a month is in that strategy's post-publication window and has a return.
    """
    returns = np.asarray(returns, dtype=float)
    mean, se = ragged_stats(returns, mask_pp, lags)
    resampled = np.empty((draws, returns.shape[1]))
    for b, index in enumerate(_draws([mask_pp], draws, mean_block, min_months, seed)):
        mean_b, se_b = ragged_stats(returns[index], mask_pp[index], lags)
        resampled[b] = (mean_b - mean) / se_b
    return rw_adjust(mean / se, resampled)


def romano_wolf_decline(returns, mask_is, mask_pp, lags: int, draws: int, mean_block: float, min_months: int, seed: int) -> np.ndarray:
    """Adjusted p-values for "the mean fell after publication", one per column."""
    returns = np.asarray(returns, dtype=float)
    mean_is, se_is = ragged_stats(returns, mask_is, lags)
    mean_pp, se_pp = ragged_stats(returns, mask_pp, lags)
    fall = mean_is - mean_pp
    resampled = np.empty((draws, returns.shape[1]))
    for b, index in enumerate(_draws([mask_is, mask_pp], draws, mean_block, min_months, seed)):
        is_b, se_is_b = ragged_stats(returns[index], mask_is[index], lags)
        pp_b, se_pp_b = ragged_stats(returns[index], mask_pp[index], lags)
        resampled[b] = ((is_b - pp_b) - fall) / np.sqrt(se_is_b**2 + se_pp_b**2)
    return rw_adjust(fall / np.sqrt(se_is**2 + se_pp**2), resampled)
