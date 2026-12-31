"""Form portfolios from a signal and earn next month's return."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from pot.portfolio.sorts import assign_quantiles

COLUMNS = ["yyyymm", "ret_long", "ret_short", "ret_ls", "n_long", "n_short", "n_long_missing", "n_short_missing"]


@dataclass(frozen=True)
class SortSettings:
    n_quantiles: int
    weighting: str  # "equal" or "value"
    breakpoints: str  # "all" or "nyse"
    sign: int  # +1: high signal is the long side; -1: low signal is the long side
    min_stocks: int = 1  # skip a month when either side holds fewer stocks than this


def long_short_returns(
    signal: pd.DataFrame,
    ret: pd.DataFrame,
    me: pd.DataFrame,
    eligible: pd.DataFrame,
    nyse: pd.DataFrame,
    settings: SortSettings,
) -> pd.DataFrame:
    """Monthly long-minus-short returns.

    Every input is a table with the same complete-calendar index (one row
    per month, none skipped) and the same stock columns. The signal in row
    t picks portfolios; the return comes from row t+1. Weights use market
    value from row t.
    """
    months = list(signal.index)
    rows = []
    for pos in range(len(months) - 1):
        values = signal.iloc[pos].to_numpy(dtype=float)
        ok = eligible.iloc[pos].to_numpy(dtype=bool) & ~np.isnan(values)
        if settings.weighting == "value":
            weights = me.iloc[pos].to_numpy(dtype=float)
            ok &= ~np.isnan(weights) & (weights > 0)
        else:
            weights = np.ones(len(values))
        cut_set = ok & nyse.iloc[pos].to_numpy(dtype=bool) if settings.breakpoints == "nyse" else ok
        if not ok.any() or not cut_set.any():
            continue
        group = np.zeros(len(values), dtype=int)
        group[ok] = assign_quantiles(values[ok], values[cut_set], settings.n_quantiles)
        earned = ret.iloc[pos + 1].to_numpy(dtype=float)
        sides = {}
        for name, number in (("high", settings.n_quantiles), ("low", 1)):
            formed = group == number
            held = formed & ~np.isnan(earned)
            n_held = int(held.sum())
            side_return = float(np.average(earned[held], weights=weights[held])) if n_held else np.nan
            sides[name] = (side_return, int(formed.sum()), n_held)
        long, short = (sides["high"], sides["low"]) if settings.sign > 0 else (sides["low"], sides["high"])
        if min(long[2], short[2]) < max(1, settings.min_stocks):
            continue
        rows.append(
            {
                "yyyymm": months[pos + 1],
                "ret_long": long[0],
                "ret_short": short[0],
                "ret_ls": long[0] - short[0],
                "n_long": long[1],
                "n_short": short[1],
                "n_long_missing": long[1] - long[2],
                "n_short_missing": short[1] - short[2],
            }
        )
    return pd.DataFrame(rows, columns=COLUMNS)
