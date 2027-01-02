# Built and tested on made-up data. Not part of version 1.
"""Spreads for stocks without a direct estimate: a similar stock's, or a table's.

All spreads here are FULL spreads as decimals.
"""

import numpy as np
import pandas as pd

from pot.costs.checks import check_same_labels
from pot.costs.rules import N_DECILES, CostRules
from pot.portfolio.sorts import assign_quantiles

CHUNK = 500  # stocks searched at a time, to keep the distance table small


def _ranks(values: np.ndarray) -> tuple[np.ndarray, float]:
    """Ranks from 1 (missing values have none; ties share the average), and the step that scales them to 0..1.

    Kept apart so that equal gaps between ranks stay exactly equal and ties are true ties.
    """
    ranks = pd.Series(values).rank().to_numpy()
    return ranks, 1.0 / max(int((~np.isnan(ranks)).sum()) - 1, 1)


def _nearest(targets: np.ndarray, donors: np.ndarray, measures: list[tuple[np.ndarray, float]]) -> np.ndarray:
    """For each target the position of the closest donor; the first donor wins a tie."""
    found = []
    for start in range(0, len(targets), CHUNK):
        chunk = targets[start : start + CHUNK]
        squared = np.zeros((len(chunk), len(donors)))
        for ranks, step in measures:
            squared += ((ranks[chunk, None] - ranks[None, donors]) * step) ** 2
        found.append(donors[squared.argmin(axis=1)])
    return np.concatenate(found)


def _fill_month(direct: np.ndarray, me: np.ndarray, volatility: np.ndarray, wanted: np.ndarray) -> np.ndarray:
    """One month, with stocks in permno order."""
    out = direct.copy()
    size = _ranks(np.where(me > 0, me, np.nan))
    risk = _ranks(volatility)
    has_size, has_risk = ~np.isnan(size[0]), ~np.isnan(risk[0])
    donor = ~np.isnan(direct) & has_size
    target = np.isnan(direct) & has_size & wanted
    on_both = target & has_risk if (donor & has_risk).any() else np.zeros(len(out), dtype=bool)
    for chosen, donors, measures in (
        (on_both, donor & has_risk, [size, risk]),
        (target & ~on_both, donor, [size]),
    ):
        if chosen.any() and donors.any():
            out[chosen] = direct[_nearest(np.flatnonzero(chosen), np.flatnonzero(donors), measures)]
    return out


def fill_from_nearest(
    direct: pd.DataFrame, me: pd.DataFrame, volatility: pd.DataFrame, wanted: pd.DataFrame | None = None
) -> pd.DataFrame:
    """Give stocks without a spread that of the most similar stock in the same month.

    Similar means the smallest distance between (size rank, volatility rank).
    Ranks run from 0 to 1 over all stocks in the table that month. Without a
    volatility the size rank alone decides. Ties go to the lowest permno.
    Stocks without a market value, and months without any direct spread, stay
    missing. wanted, if given, marks the stocks worth filling.
    """
    check_same_labels(direct=direct, me=me, volatility=volatility)
    if wanted is None:
        wanted = pd.DataFrame(True, index=direct.index, columns=direct.columns)
    check_same_labels(direct=direct, wanted=wanted)
    order = np.argsort(direct.columns.to_numpy())
    spread, size, risk = (t.to_numpy(dtype=float)[:, order] for t in (direct, me, volatility))
    wanted_values = wanted.to_numpy(dtype=bool)[:, order]
    out = np.empty_like(spread)
    for row in range(len(spread)):
        out[row, order] = _fill_month(spread[row], size[row], risk[row], wanted_values[row])
    return pd.DataFrame(out, index=direct.index, columns=direct.columns)


def size_deciles(me: pd.DataFrame) -> pd.DataFrame:
    """Size decile within each month over all stocks in the table: 1 = largest.

    A stock without a positive market value gets decile 10.
    """
    out = np.full(me.shape, N_DECILES)
    for row, values in enumerate(me.to_numpy(dtype=float)):
        known = values > 0
        if known.any():
            group = assign_quantiles(values[known], values[known], N_DECILES)
            out[row, known] = N_DECILES + 1 - group
    return pd.DataFrame(out, index=me.index, columns=me.columns)


def table_spread(me: pd.DataFrame, rules: CostRules) -> pd.DataFrame:
    """The rule-of-thumb FULL spread by size decile and era, for every stock-month."""
    by_month = np.full((len(me), N_DECILES), np.nan)
    years = np.asarray(me.index) // 100
    for era in rules.fallback_table:
        inside = (years >= era.first_year) & (years <= (era.last_year or np.inf))
        by_month[inside] = era.spreads
    uncovered = int(np.isnan(by_month[:, 0]).sum())
    if uncovered:
        raise ValueError(f"the fallback table has no era for {uncovered} months")
    deciles = size_deciles(me).to_numpy()
    return pd.DataFrame(np.take_along_axis(by_month, deciles - 1, axis=1), index=me.index, columns=me.columns)
