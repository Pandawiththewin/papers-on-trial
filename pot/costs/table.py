# Built and tested on made-up data. Not part of version 1.
"""The half-spread of every stock-month that may trade, built once for a data file.

It depends on the data and the cost rules only, never on a paper, so every
paper run on the same data shares one table.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from pot.costs.model import half_spreads, stocks_that_may_trade
from pot.costs.proxies import proxy_spread
from pot.costs.quotes import monthly_quoted_spread
from pot.costs.rules import CostRules
from pot.data.universe import universe_ff
from pot.data.view import PanelView

PUBLIC_COLUMNS = ["permno", "yyyymm", "BidAskSpread", "RealizedVol", "IdioVol3F"]


@dataclass(frozen=True)
class SpreadInputs:
    daily_quotes: pd.DataFrame | None  # closing quotes, see pot.costs.quotes; None if the panel ends before they start
    public_signals: pd.DataFrame  # long, PUBLIC_COLUMNS: a FULL spread and two volatilities, as decimals
    price_level: pd.Series  # by yyyymm, covering the panel's months and the base month of the cost rules


@dataclass(frozen=True)
class SpreadTable:
    half: pd.DataFrame  # the HALF-spread as a decimal, months by stocks; missing where no trade is possible
    source: pd.DataFrame  # where each half-spread came from, see pot.costs.model
    dropped_rows: dict[str, int]  # rows of each input whose stock or month is not in the panel


def _unknown_rows(permnos: pd.Series, months: pd.Series, like: pd.DataFrame) -> int:
    return int((~(permnos.isin(like.columns) & months.isin(like.index))).sum())


def _quoted(daily: pd.DataFrame | None, like: pd.DataFrame, rules: CostRules) -> tuple[pd.DataFrame, int]:
    """The FULL quoted spread in the shape of like, and the number of daily rows dropped."""
    if daily is None:
        uncovered = int((like.index >= rules.quote_era_start).sum())
        if uncovered:
            raise ValueError(f"daily quotes are needed for {uncovered} months")
        return pd.DataFrame(np.nan, index=like.index, columns=like.columns), 0
    quoted, _ = monthly_quoted_spread(daily, rules)
    months = daily["dlycaldt"].dt.year * 100 + daily["dlycaldt"].dt.month
    return quoted.reindex(index=like.index, columns=like.columns), _unknown_rows(daily["permno"], months, like)


def _public_tables(signals: pd.DataFrame, like: pd.DataFrame) -> tuple[dict[str, pd.DataFrame], int]:
    """Each public measure in the shape of like, and the number of rows dropped."""
    missing = sorted(set(PUBLIC_COLUMNS) - set(signals.columns))
    if missing:
        raise ValueError(f"public signals: missing columns {missing}")
    duplicates = int(signals.duplicated(["permno", "yyyymm"]).sum())
    if duplicates:
        raise ValueError(f"public signals: {duplicates} duplicate (permno, yyyymm) rows")
    tables = {
        name: signals.pivot(index="yyyymm", columns="permno", values=name).reindex(index=like.index, columns=like.columns)
        for name in PUBLIC_COLUMNS[2:]
    }
    return tables, _unknown_rows(signals["permno"], signals["yyyymm"], like)


def build_spread_table(panel: pd.DataFrame, inputs: SpreadInputs, rules: CostRules) -> SpreadTable:
    """The half-spreads for a monthly panel, on the calendar and stock list of PanelView(panel).

    A stock or month of the inputs that the panel does not have is dropped
    and counted. Each stock that is in the universe this month or was last
    month gets a half-spread (see half_spreads for the order of the sources).
    """
    view = PanelView(panel)
    eligible = view.wide_flag(universe_ff(panel))
    price = view.wide("mthprc").abs()
    exchange = view.wide("primaryexch")
    quoted, daily_dropped = _quoted(inputs.daily_quotes, eligible, rules)
    public, public_dropped = _public_tables(inputs.public_signals, eligible)
    proxy, _ = proxy_spread(
        hl=public["BidAskSpread"],
        realized_vol=public["RealizedVol"],
        volume=view.wide("mthvol"),
        price=price,
        exchange=exchange.where(exchange != ""),  # an empty text means the exchange is not known
        price_level=inputs.price_level,
        rules=rules,
    )
    half, source = half_spreads(
        needed=stocks_that_may_trade(eligible),
        me=price * view.wide("shrout") / 1000.0,
        volatility=public["IdioVol3F"],
        quoted=quoted,
        proxy=proxy,
        rules=rules,
    )
    return SpreadTable(half, source, {"daily_quotes": daily_dropped, "public_signals": public_dropped})
