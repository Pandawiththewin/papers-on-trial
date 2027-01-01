"""What a sealed release says about trading costs, computed here from the engine's trades.

One total per block of months leaves, never the cost of a month: a month's cost can
be the cost of one thinly traded stock. A block is a calendar year of a window. Each
block must be spread over many stocks. If a year is not, its window leaves one total
for all its months, and if that is not either, nothing leaves at all.
"""

import math
from dataclasses import dataclass
from itertools import groupby

import numpy as np
import pandas as pd

from pot.costs.model import PHRASES, card_phrases
from pot.costs.turnover import SIDES, CostResult
from pot.vault.differencing import CostRelease
from pot.vault.report import COST_WINDOWS, block_months, released_by_window
from pot.vault.rules import ReleaseRules

TINY = 1e-9  # forgives rounding noise in sums, nothing more


class CostConcentrated(ValueError):
    """A few stocks make up most of what a cost number would tell. Nothing is released then."""


@dataclass(frozen=True)
class Charged:
    """The engine's costs for the whole record of a run. Stock-level data: it stays in the vault."""

    result: CostResult
    source: pd.DataFrame  # where each half-spread came from, see pot.costs.model


def spread_over_stocks(amounts: pd.Series, rules: ReleaseRules) -> bool:
    """Whether a sum is made up by enough stocks. amounts: one row per stock. A sum of exactly zero is fine."""
    amounts = amounts[amounts != 0.0]
    if amounts.empty:
        return True
    shares = amounts / amounts.sum()
    return bool(
        len(shares) >= rules.min_stocks
        and shares.max() <= rules.max_weight + TINY
        and 1.0 / (shares**2).sum() >= rules.min_effective - TINY
    )


def _cost_by_stock(trades: pd.DataFrame, months) -> pd.Series:
    return trades[trades["yyyymm"].isin(months)].groupby("permno")["cost"].sum()


def cost_blocks(trades: pd.DataFrame, months: list[int], rules: ReleaseRules) -> list[list[int]]:
    """The released months of one window, cut into blocks that may leave."""
    years = [list(year) for _, year in groupby(months, key=lambda month: month // 100)]
    if all(spread_over_stocks(_cost_by_stock(trades, year), rules) for year in years):
        return years
    if spread_over_stocks(_cost_by_stock(trades, months), rules):
        return [months]
    raise CostConcentrated("a few stocks make up most of a window's trading costs")


def _rounded(value: float, decimals: int) -> float:
    return round(float(value), decimals) + 0.0


def _window_averages(trades: pd.DataFrame, n_months: int, rules: ReleaseRules) -> dict | None:
    """Average turnover of each side and the average spread paid over the released months of a window."""
    if n_months < rules.min_months_for_statistics:
        return None
    one_way = {}
    for side in SIDES:
        by_stock = trades[trades["side"] == side].groupby("permno")["amount"].sum()
        if not spread_over_stocks(by_stock, rules):  # the average would say how much of a few stocks was traded
            raise CostConcentrated("a few stocks make up most of a window's trading")
        one_way[side] = 0.5 * float(by_stock.sum())
    traded = sum(one_way.values())
    return {
        **{f"turnover_{side}": _rounded(one_way[side] / n_months, rules.cost_decimals) for side in SIDES},
        "spread_paid": _rounded(trades["cost"].sum() / traded, rules.cost_decimals) if traded > 0 else None,
    }


def _precision(windows, rules: ReleaseRules) -> float:
    """How finely a window's total cost is known from outside.

    The total is rounded, but spread paid * turnover * months gives it a second time, and more finely
    when a window has very little trading. Take the finest.
    """
    unit = 10.0**-rules.return_decimals
    finest = [unit]
    for averages, n_months in windows:
        if averages is not None and averages["spread_paid"] is not None:
            turnover = averages["turnover_long"] + averages["turnover_short"]
            finest.append(10.0**-rules.cost_decimals * n_months * (turnover + averages["spread_paid"]))
    return min(finest)


def release_costs(charged: Charged, months: dict[str, list[int]], rules: ReleaseRules) -> tuple[dict, CostRelease]:
    """The report's costs, and the stock-level record of them for the ledger.

    months holds the released months of each window, in time order. Raises CostConcentrated when
    costs or trading hang on a few stocks. Trades of other months are not told about anywhere.
    """
    trades = charged.result.trades
    trades = trades.assign(amount=trades["trade"].astype(float).abs(), cost=trades["cost"].astype(float))
    numbers = trades[["amount", "cost"]].to_numpy()
    if not np.isfinite(numbers).all() or (numbers < 0).any():
        raise ValueError("costs and traded amounts must be finite and not negative")
    trades = trades[trades["yyyymm"].isin([month for window in months.values() for month in window])]
    blocks, windows = [], {}
    for name in COST_WINDOWS:
        mine = trades[trades["yyyymm"].isin(months[name])]
        if months[name]:
            blocks += cost_blocks(mine, months[name], rules)
        windows[name] = _window_averages(mine, len(months[name]), rules)
    sources = None
    if (trades["amount"] > 0).any():
        shares = card_phrases(trades, charged.source)
        sources = {label: _rounded(shares[phrase], rules.source_share_decimals) for label, phrase in PHRASES.items()}
    costs = {
        "blocks": [
            {"first_month": int(block[0]), "months": len(block),
             "cost": _rounded(_cost_by_stock(trades, block).sum(), rules.return_decimals)}
            for block in blocks
        ],
        "windows": windows,
        "sources": sources,
    }  # fmt: skip
    cells = trades.groupby(["yyyymm", "permno"], as_index=False)[["amount", "cost"]].sum()
    precision = _precision([(windows[name], len(months[name])) for name in COST_WINDOWS], rules)
    return costs, CostRelease(cells, tuple(tuple(block) for block in blocks), precision)


def costs_follow(report: dict, rules: ReleaseRules) -> bool:
    """Outside the vault: whether a valid report's averages are there when they should be and agree with its totals."""
    totals = dict(zip(block_months(report), report["costs"]["blocks"]))
    for name, released in released_by_window(report).items():
        averages = report["costs"]["windows"][name]
        if (averages is None) != (len(released) < rules.min_months_for_statistics):
            return False
        if averages is None:
            continue
        mine = [block["cost"] for months, block in totals.items() if months[0] in released]
        turnover, spread = averages["turnover_long"] + averages["turnover_short"], averages["spread_paid"] or 0.0
        half, half_total = 0.5 * 10.0**-rules.cost_decimals, 0.5 * 10.0**-rules.return_decimals
        # Each number may be off by half a unit of its last decimal; two turnovers are added.
        slack = len(mine) * half_total + len(released) * (half * turnover + 2 * half * spread + 2 * half**2)
        if not math.isclose(sum(mine), spread * turnover * len(released), rel_tol=0.0, abs_tol=slack + TINY):
            return False
    return True
