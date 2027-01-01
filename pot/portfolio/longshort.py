"""Form portfolios from a signal and earn next month's return."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from pot.portfolio.sorts import assign_quantiles

COLUMNS = [
    "yyyymm", "ret_long", "ret_short", "ret_ls", "n_long", "n_short", "n_long_missing", "n_short_missing",
    "n_eff_long", "n_eff_short", "max_weight_long", "max_weight_short",
]
HOLDING_COLUMNS = ["yyyymm", "side", "permno", "weight"]


@dataclass(frozen=True)
class SortSettings:
    n_quantiles: int
    weighting: str  # "equal" or "value"
    breakpoints: str  # "all" or "nyse"
    sign: int  # +1: high signal is the long side; -1: low signal is the long side
    min_stocks: int = 1  # skip a month when either side holds fewer stocks than this


@dataclass(frozen=True)
class _Side:
    ret: float
    n_formed: int
    permnos: np.ndarray  # stocks that have a return in the holding month
    shares: np.ndarray  # their weights, adding up to 1

    @property
    def n_effective(self) -> float:
        """One divided by the sum of squared weights: 20 equal stocks count as 20, a lopsided 20 as fewer."""
        return 1.0 / float(self.shares @ self.shares)


def _side(formed: np.ndarray, earned: np.ndarray, weights: np.ndarray, permnos: np.ndarray) -> _Side:
    held = formed & ~np.isnan(earned)
    if not held.any():
        return _Side(np.nan, int(formed.sum()), permnos[held], weights[held])
    shares = weights[held] / weights[held].sum()
    ret = float(np.average(earned[held], weights=weights[held]))
    return _Side(ret, int(formed.sum()), permnos[held], shares)


def long_short_detail(
    signal: pd.DataFrame,
    ret: pd.DataFrame,
    me: pd.DataFrame,
    eligible: pd.DataFrame,
    nyse: pd.DataFrame,
    settings: SortSettings,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Monthly long-minus-short returns, and the holdings behind them.

    Every input is a table with the same complete-calendar index (one row
    per month, none skipped) and the same stock columns. The signal in row
    t picks portfolios; the return comes from row t+1. Weights use market
    value from row t.

    The holdings table has one row per month, side and stock that earned a
    return. It is stock-level data: on licensed data it never leaves the vault.
    """
    months = list(signal.index)
    permnos = signal.columns.to_numpy()
    signals, listed, on_nyse = (table.to_numpy() for table in (signal.astype(float), eligible.astype(bool), nyse.astype(bool)))
    returns, sizes = ret.to_numpy(dtype=float), me.to_numpy(dtype=float)
    rows = []
    holdings = []  # one (month, side name, side) after the other; one table at the end is much faster than one each
    for pos in range(len(months) - 1):
        values = signals[pos]
        ok = listed[pos] & ~np.isnan(values)
        if settings.weighting == "value":
            weights = sizes[pos]
            ok &= ~np.isnan(weights) & (weights > 0)
        else:
            weights = np.ones(len(values))
        cut_set = ok & on_nyse[pos] if settings.breakpoints == "nyse" else ok
        if not ok.any() or not cut_set.any():
            continue
        group = np.zeros(len(values), dtype=int)
        group[ok] = assign_quantiles(values[ok], values[cut_set], settings.n_quantiles)
        earned = returns[pos + 1]
        high = _side(group == settings.n_quantiles, earned, weights, permnos)
        low = _side(group == 1, earned, weights, permnos)
        long, short = (high, low) if settings.sign > 0 else (low, high)
        if min(len(long.permnos), len(short.permnos)) < max(1, settings.min_stocks):
            continue
        month = months[pos + 1]
        rows.append(
            {
                "yyyymm": month,
                "ret_long": long.ret,
                "ret_short": short.ret,
                "ret_ls": long.ret - short.ret,
                "n_long": long.n_formed,
                "n_short": short.n_formed,
                "n_long_missing": long.n_formed - len(long.permnos),
                "n_short_missing": short.n_formed - len(short.permnos),
                "n_eff_long": long.n_effective,
                "n_eff_short": short.n_effective,
                "max_weight_long": float(long.shares.max()),
                "max_weight_short": float(short.shares.max()),
            }
        )
        holdings += [(month, "long", long), (month, "short", short)]
    if not holdings:
        return pd.DataFrame(rows, columns=COLUMNS), pd.DataFrame(columns=HOLDING_COLUMNS)
    count = [len(side.permnos) for _, _, side in holdings]
    held = pd.DataFrame(
        {
            "yyyymm": np.repeat([month for month, _, _ in holdings], count),
            "side": np.repeat(np.array([name for _, name, _ in holdings], dtype=object), count),
            "permno": np.concatenate([side.permnos for _, _, side in holdings]),
            "weight": np.concatenate([side.shares for _, _, side in holdings]),
        }
    ).astype({"side": "str"})
    return pd.DataFrame(rows, columns=COLUMNS), held


def long_short_returns(
    signal: pd.DataFrame,
    ret: pd.DataFrame,
    me: pd.DataFrame,
    eligible: pd.DataFrame,
    nyse: pd.DataFrame,
    settings: SortSettings,
) -> pd.DataFrame:
    """The monthly table of long_short_detail, without the holdings."""
    return long_short_detail(signal, ret, me, eligible, nyse, settings)[0]
