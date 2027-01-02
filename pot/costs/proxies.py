# Built and tested on made-up data. Not part of version 1.
"""Spread estimates for months before usable closing quotes.

Two members: hl, the public high-low estimate, which the caller supplies,
and vov, the volume-over-volatility estimate computed here. All tables are
wide and hold FULL spreads as decimals.
"""

import numpy as np
import pandas as pd

from pot.costs.checks import check_between, check_decimal, check_same_labels
from pot.costs.rules import CostRules


def adjust_nasdaq_volume(volume: pd.DataFrame, exchange: pd.DataFrame, rules: CostRules) -> pd.DataFrame:
    """Share volume with NASDAQ's double counting divided out."""
    divisor = pd.Series(1.0, index=volume.index)
    for row in sorted(rules.nasdaq_volume_divisors, key=lambda row: row.last_month, reverse=True):
        divisor[volume.index <= row.last_month] = row.divisor
    return volume.where(exchange != "Q", volume.div(divisor, axis=0))


def _deflator(price_level: pd.Series, months: pd.Index, rules: CostRules) -> pd.Series:
    """The price level divided by its value in the base month."""
    base = price_level.get(rules.deflator_base_month, np.nan)
    if not base > 0:
        raise ValueError("price_level has no positive value in the base month")
    levels = price_level.reindex(months)
    missing = int((~(levels > 0)).sum())
    if missing:
        raise ValueError(f"price_level is missing or not positive in {missing} of {len(months)} months")
    return levels / base


def volume_volatility_spread(
    realized_vol: pd.DataFrame,
    volume: pd.DataFrame,
    price: pd.DataFrame,
    exchange: pd.DataFrame,
    price_level: pd.Series,
    rules: CostRules,
) -> pd.DataFrame:
    """The volume-over-volatility estimate of the FULL spread, as a decimal.

    constant * volatility^(2/3) / (average daily dollar volume in base-month
    dollars)^(1/3). realized_vol is the standard deviation of daily returns
    in the month as a decimal, volume the month's volume in single shares
    (not hundreds), price the month-end price in dollars. A stock-month with
    no volume or no volatility has no estimate.
    """
    check_decimal("realized_vol", realized_vol, rules.max_spread)
    shares = adjust_nasdaq_volume(volume, exchange, rules)
    dollars = shares * price.abs() / rules.trading_days_per_month
    real_dollars = dollars.div(_deflator(price_level, volume.index, rules), axis=0)
    spread = rules.vov_constant * realized_vol ** (2.0 / 3.0) / real_dollars.where(real_dollars > 0) ** (1.0 / 3.0)
    return spread.where(realized_vol > 0)


def apply_exclusions(
    spread: pd.DataFrame, measure: str, exchange: pd.DataFrame, rules: CostRules
) -> pd.DataFrame:
    """Blank the months in which this measure is unreliable on an exchange, or the exchange is unknown."""
    keep = exchange.notna()
    for row in rules.exclusions:
        if row.measure == measure:
            early = np.asarray(spread.index <= row.last_month)[:, None]
            keep &= ~((exchange == row.exchange) & early)
    return spread.where(keep)


def winsorise(table: pd.DataFrame, quantile: float) -> pd.DataFrame:
    """Lower every value above the pooled quantile (all months and stocks together) to that quantile."""
    values = table.to_numpy(dtype=float)
    if np.isnan(values).all():
        return table
    return table.clip(upper=float(np.nanquantile(values, quantile)))


def proxy_spread(
    hl: pd.DataFrame,
    realized_vol: pd.DataFrame,
    volume: pd.DataFrame,
    price: pd.DataFrame,
    exchange: pd.DataFrame,
    price_level: pd.Series,
    rules: CostRules,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The mean of the available estimates (FULL spread, decimal), and how many there were (0 to 2).

    Each member loses its excluded stock-months first and is then capped at
    its pooled quantile. A mean still above rules.max_spread is set to it.
    There is no estimate from rules.quote_era_start on, where closing quotes
    take over. So those months do not count in the quantile, and newer data
    never moves an older spread.
    """
    check_same_labels(hl=hl, realized_vol=realized_vol, volume=volume, price=price, exchange=exchange)
    check_decimal("hl", hl, rules.max_spread)
    vov = volume_volatility_spread(realized_vol, volume, price, exchange, price_level, rules)
    before_quotes = hl.index[hl.index < rules.quote_era_start]
    members = [
        winsorise(apply_exclusions(table, measure, exchange, rules).loc[before_quotes], rules.winsor_quantile).reindex(hl.index)
        for measure, table in (("hl", hl), ("vov", vov))
    ]
    count = members[0].notna().astype(int) + members[1].notna().astype(int)
    total = members[0].fillna(0.0) + members[1].fillna(0.0)
    spread = (total / count.where(count > 0)).clip(upper=rules.max_spread)
    check_between("proxy spread", spread, 0.0, rules.max_spread)
    return spread, count
