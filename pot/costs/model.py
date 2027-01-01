# Built and tested on made-up data. Not part of version 1.
"""The cost of a trade for every stock-month, and where each number came from."""

import numpy as np
import pandas as pd

from pot.costs.checks import check_between, check_same_labels
from pot.costs.fill import fill_from_nearest, table_spread
from pot.costs.rules import CostRules
from pot.trial.spec import MAX_HOLDING_MONTHS

QUOTES, ESTIMATED, FILLED, TABLE = "quotes", "estimated", "filled", "table"
PHRASES = {  # what a paper's card says about each source
    QUOTES: "from closing quotes",
    ESTIMATED: "estimated from prices and volume",
    FILLED: "borrowed from a similar stock",
    TABLE: "rule of thumb",
}


def stocks_that_may_trade(eligible: pd.DataFrame, months: int = MAX_HOLDING_MONTHS) -> pd.DataFrame:
    """Stocks that need a spread: eligible this month (may be bought) or in one of the `months` before (may be sold).

    A stock picked in month m was eligible then. It is traded at the end of
    every month until its holding period ends, whether or not it is still
    eligible, and no spec may hold longer than `months`. The index must be a
    complete calendar.
    """
    return eligible.astype(float).rolling(months + 1, min_periods=1).max().astype(bool)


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


def card_phrases(trades: pd.DataFrame, source: pd.DataFrame) -> dict[str, float]:
    """The share of trading, by size of trade, behind each of the four phrases on a paper's card.

    trades is the table from net_returns and source the one from
    half_spreads. The shares add up to one, or are all missing without trades.
    """
    row = source.index.get_indexer(trades["trade_month"])
    column = source.columns.get_indexer(trades["permno"])
    found = (row >= 0) & (column >= 0)
    labels = np.full(len(trades), None, dtype=object)
    labels[found] = source.to_numpy()[row[found], column[found]]
    unknown = int((~np.isin(labels.astype(str), list(PHRASES))).sum())
    if unknown:
        raise ValueError(f"{unknown} trades have no spread source")
    size = trades["trade"].abs().to_numpy(dtype=float)
    total = size.sum()
    return {
        phrase: float(size[labels == label].sum() / total) if total > 0 else float("nan")
        for label, phrase in PHRASES.items()
    }
