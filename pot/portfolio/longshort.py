"""Form portfolios from a signal and earn the returns of the months after.

The stocks picked at the end of one formation month are a cohort. A cohort is
held for a fixed number of months, so several can be held at the same time.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from pot.portfolio.sorts import assign_quantiles

COLUMNS = [
    "yyyymm", "ret_long", "ret_short", "ret_ls", "n_long", "n_short", "n_long_missing", "n_short_missing",
    "n_eff_long", "n_eff_short", "max_weight_long", "max_weight_short",
]
HOLDING_COLUMNS = ["yyyymm", "side", "permno", "weight"]
EVERY_MONTH = tuple(range(1, 13))


@dataclass(frozen=True)
class SortSettings:
    """pot.trial.spec checks that the settings fit together."""

    n_quantiles: int | None  # not used with thresholds
    weighting: str  # "equal" or "value"
    breakpoints: str | None  # "all" or "nyse"; not used with thresholds
    sign: int  # +1: high signal is the long side; -1: low signal is the long side. Not used with thresholds
    min_stocks: int = 1  # skip a month when either side holds fewer stocks than this
    formation_months: tuple[int, ...] = EVERY_MONTH  # calendar months at whose end a cohort is formed
    holding_months: int = 1
    sort: str = "quantiles"  # or "thresholds"
    long_cut: tuple[str, float] | None = None  # with thresholds: ("at_least" or "at_most", value)
    short_cut: tuple[str, float] | None = None


@dataclass(frozen=True)
class _Tables:
    """The inputs as plain arrays, one row per month and one column per stock."""

    signal: np.ndarray
    listed: np.ndarray
    on_nyse: np.ndarray
    returns: np.ndarray
    size: np.ndarray  # what weights are proportional to: market value, or one for equal weights


@dataclass(frozen=True)
class _Cohort:
    formed: int  # row of the formation month
    long: np.ndarray  # columns of its stocks, in order
    short: np.ndarray


@dataclass(frozen=True)
class _Side:
    """One side of one cohort, or of all cohorts together, in one holding month."""

    ret: float
    members: np.ndarray  # columns of the stocks picked at formation
    held: np.ndarray  # those of them that carry weight
    shares: np.ndarray  # their weights, adding up to 1

    @property
    def n_effective(self) -> float:
        """One divided by the sum of squared weights: 20 equal stocks count as 20, a lopsided 20 as fewer."""
        return 1.0 / float(self.shares @ self.shares)


def _passes(values: np.ndarray, cut: tuple[str, float]) -> np.ndarray:
    return values >= cut[1] if cut[0] == "at_least" else values <= cut[1]


def _form(tables: _Tables, pos: int, settings: SortSettings) -> _Cohort | None:
    """The cohort formed at the end of month pos, from that month's row alone. None when no stock can be sorted."""
    values, size = tables.signal[pos], tables.size[pos]
    ok = tables.listed[pos] & ~np.isnan(values) & ~np.isnan(size) & (size > 0)
    if settings.sort == "thresholds":
        long, short = (ok & _passes(values, cut) for cut in (settings.long_cut, settings.short_cut))
        return _Cohort(pos, np.flatnonzero(long), np.flatnonzero(short))
    cut_set = ok & tables.on_nyse[pos] if settings.breakpoints == "nyse" else ok
    if not ok.any() or not cut_set.any():
        return None
    group = np.zeros(len(values), dtype=int)
    group[ok] = assign_quantiles(values[ok], values[cut_set], settings.n_quantiles)
    high, low = np.flatnonzero(group == settings.n_quantiles), np.flatnonzero(group == 1)
    return _Cohort(pos, high, low) if settings.sign > 0 else _Cohort(pos, low, high)


def _hold(members: np.ndarray, earned: np.ndarray, size: np.ndarray) -> _Side | None:
    """One side of a cohort in a month with these returns, weighted by the size one month before. None when empty."""
    held = members[~np.isnan(earned[members]) & (size[members] > 0)]  # a missing size is not above zero
    if not len(held):
        return None
    weights = size[held]
    return _Side(float(np.average(earned[held], weights=weights)), members, held, weights / weights.sum())


def _combine(sides: list[_Side], n_stocks: int) -> _Side:
    """The plain average of the same side of several cohorts, stock by stock."""
    total = np.zeros(n_stocks)
    picked = np.zeros(n_stocks, dtype=bool)
    for side in sides:
        total[side.held] += side.shares
        picked[side.members] = True
    held = np.flatnonzero(total)
    ret = sum(side.ret for side in sides) / len(sides)
    return _Side(ret, np.flatnonzero(picked), held, total[held] / len(sides))


def _month_row(month: int, long: _Side, short: _Side, ret_ls: float) -> dict:
    row = {"yyyymm": month, "ret_long": long.ret, "ret_short": short.ret, "ret_ls": ret_ls}
    for name, side in (("long", long), ("short", short)):
        row[f"n_{name}"] = len(side.members)
        row[f"n_{name}_missing"] = len(side.members) - len(side.held)
        row[f"n_eff_{name}"] = side.n_effective
        row[f"max_weight_{name}"] = float(side.shares.max())
    return row


def _holdings_table(holdings: list[tuple[int, str, _Side]], permnos: np.ndarray) -> pd.DataFrame:
    """One table at the end is much faster than one for each month and side."""
    if not holdings:
        return pd.DataFrame(columns=HOLDING_COLUMNS)
    count = [len(side.held) for _, _, side in holdings]
    return pd.DataFrame(
        {
            "yyyymm": np.repeat([month for month, _, _ in holdings], count),
            "side": np.repeat(np.array([name for _, name, _ in holdings], dtype=object), count),
            "permno": np.concatenate([permnos[side.held] for _, _, side in holdings]),
            "weight": np.concatenate([side.shares for _, _, side in holdings]),
        }
    ).astype({"side": "str"})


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
    per month, none skipped) and the same stock columns. When row f is a
    formation month, its signal and eligibility pick a cohort, whose stocks
    and sides then stay fixed. The cohort earns the returns of rows f+1 to
    f+holding_months. In row t its weights are equal, or follow the market
    value of row t-1, over its stocks that have a return in row t (and, for
    value weights, that market value). A cohort with an empty side is left
    out of that month. The strategy is the plain average over the cohorts
    held in the month, in its returns and in its weights.

    The counts describe the combined sides: n_long is the number of
    different stocks in the cohorts that count, n_long_missing those of them
    that carry no weight.

    The holdings table has one row per month, side and stock that carries
    weight; a stock can be on both sides. It is stock-level data: on licensed
    data it never leaves the vault.
    """
    months = list(signal.index)
    permnos = signal.columns.to_numpy()
    tables = _Tables(
        signal=signal.to_numpy(dtype=float),
        listed=eligible.to_numpy(dtype=bool),
        on_nyse=nyse.to_numpy(dtype=bool),
        returns=ret.to_numpy(dtype=float),
        size=me.to_numpy(dtype=float) if settings.weighting == "value" else np.ones(me.shape),
    )
    rows, holdings = [], []
    cohorts: list[_Cohort] = []
    for pos in range(1, len(months)):
        before = pos - 1
        if months[before] % 100 in settings.formation_months:
            formed = _form(tables, before, settings)
            cohorts += [] if formed is None else [formed]
        cohorts = [cohort for cohort in cohorts if pos - cohort.formed <= settings.holding_months]
        pairs = [[_hold(side, tables.returns[pos], tables.size[before]) for side in (c.long, c.short)] for c in cohorts]
        pairs = [(long, short) for long, short in pairs if long is not None and short is not None]
        if not pairs:
            continue
        long, short = (_combine(list(sides), len(permnos)) for sides in zip(*pairs))
        if min(len(long.held), len(short.held)) < settings.min_stocks:
            continue
        month = months[pos]
        rows.append(_month_row(month, long, short, sum(one.ret - other.ret for one, other in pairs) / len(pairs)))
        holdings += [(month, "long", long), (month, "short", short)]
    return pd.DataFrame(rows, columns=COLUMNS), _holdings_table(holdings, permnos)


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
