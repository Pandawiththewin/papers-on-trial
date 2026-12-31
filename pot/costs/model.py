"""The cost of a trade for every stock-month, and where each number came from."""

import numpy as np
import pandas as pd

from pot.costs.checks import check_between, check_same_labels
from pot.costs.fill import fill_from_nearest, table_spread
from pot.costs.rules import CostRules

QUOTES, ESTIMATED, FILLED, TABLE = "quotes", "estimated", "filled", "table"
FROM_QUOTES = "from closing quotes"
FROM_ESTIMATES = "estimated from prices and volume"
FROM_TABLE = "rule of thumb"


def stocks_that_may_trade(eligible: pd.DataFrame) -> pd.DataFrame:
    """Stocks that need a spread: eligible this month (may be bought) or the month before (may be sold).

    A stock held in month m was eligible in m-1 and may no longer be so when
    it is sold at the end of m. The index must be a complete calendar.
    """
    return eligible | eligible.shift(1, fill_value=False)


def half_spreads(
    needed: pd.DataFrame,
    me: pd.DataFrame,
    volatility: pd.DataFrame,
    quoted: pd.DataFrame,
    proxy: pd.DataFrame,
    rules: CostRules,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The HALF-spread (decimal) of every needed stock-month, and a table of its source.

    quoted and proxy hold FULL spreads. From rules.quote_era_start the direct
    estimate is quoted, before it proxy. A needed stock without one takes
    that of the most similar stock in the month (any stock with a direct
    estimate, needed or not), and failing that the size-by-era table. The
    source is "quotes", "estimated", "filled" or "table", and missing where
    no spread was needed.
    """
    check_same_labels(needed=needed, me=me, volatility=volatility, quoted=quoted, proxy=proxy)
    if not all(pd.api.types.is_bool_dtype(kind) for kind in needed.dtypes):
        raise ValueError("needed must be true/false in every column")
    check_between("quoted", quoted, 0.0, rules.max_spread)
    check_between("proxy", proxy, 0.0, rules.max_spread)
    quote_era = np.broadcast_to(np.asarray(needed.index >= rules.quote_era_start)[:, None], needed.shape)
    wanted = needed.to_numpy()
    direct = quoted.where(quote_era, proxy)
    filled = fill_from_nearest(direct, me, volatility, needed)

    full = filled.to_numpy(copy=True)
    left = wanted & np.isnan(full)
    rows = left.any(axis=1)
    if rows.any():
        full[rows] = np.where(left[rows], table_spread(me[rows], rules).to_numpy(), full[rows])

    source = np.full(needed.shape, None, dtype=object)
    source[wanted & quote_era] = QUOTES
    source[wanted & ~quote_era] = ESTIMATED
    source[wanted & direct.isna().to_numpy()] = FILLED
    source[left] = TABLE
    half = pd.DataFrame(np.where(wanted, full / 2.0, np.nan), index=needed.index, columns=needed.columns)
    check_between("half-spread", half, 0.0, rules.max_spread / 2)
    return half, pd.DataFrame(source, index=needed.index, columns=needed.columns)


def card_phrases(trades: pd.DataFrame, source: pd.DataFrame, rules: CostRules) -> dict[str, float]:
    """The share of trading, by size of trade, behind each phrase on a paper's card.

    trades is the table from net_returns. A spread filled from a similar
    stock counts as what that stock's spread was: closing quotes from
    rules.quote_era_start, an estimate before it.
    """
    row = source.index.get_indexer(trades["trade_month"])
    column = source.columns.get_indexer(trades["permno"])
    found = (row >= 0) & (column >= 0)
    labels = np.full(len(trades), None, dtype=object)
    labels[found] = source.to_numpy()[row[found], column[found]]
    unknown = int(pd.isna(labels).sum())
    if unknown:
        raise ValueError(f"{unknown} trades have no spread source")
    quote_era = trades["trade_month"].to_numpy() >= rules.quote_era_start
    by_era = np.where(quote_era, FROM_QUOTES, FROM_ESTIMATES)
    phrase = np.where(labels == TABLE, FROM_TABLE, by_era)
    size = trades["trade"].abs().to_numpy(dtype=float)
    total = size.sum()
    return {
        name: float(size[phrase == name].sum() / total) if total > 0 else float("nan")
        for name in (FROM_QUOTES, FROM_ESTIMATES, FROM_TABLE)
    }
