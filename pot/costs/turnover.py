# Built and tested on made-up data. Not part of version 1.
"""Turnover and trading costs from portfolio holdings.

Each side is reset to one dollar every month (the constant-dollar
convention). A trade at the end of month m costs half of the stock's spread
in month m and is charged to holding month m+1.
"""

from dataclasses import dataclass
from itertools import pairwise

import numpy as np
import pandas as pd

from pot.costs.checks import check_between
from pot.costs.rules import CostRules
from pot.data.months import add_months

SIDES = ("long", "short")
MONTHLY_COLUMNS = ["yyyymm", "to_long", "to_short", "tc_long", "tc_short", "ret_ls", "ret_net", "built_from_cash"]
TRADE_COLUMNS = ["yyyymm", "trade_month", "side", "permno", "trade", "half_spread", "cost"]


@dataclass(frozen=True)
class CostResult:
    monthly: pd.DataFrame  # one row per holding month, MONTHLY_COLUMNS
    trades: pd.DataFrame  # one row per trade, TRADE_COLUMNS; stock-level data, never leaves the vault
    n_missing_price_ret: int  # stock-months that drifted with zero because price_ret was missing


def _check_holdings(monthly: pd.DataFrame, holdings: pd.DataFrame, price_ret: pd.DataFrame) -> None:
    duplicates = int(holdings.duplicated(["yyyymm", "side", "permno"]).sum())
    if duplicates:
        raise ValueError(f"holdings has {duplicates} duplicate (yyyymm, side, permno) rows")
    if monthly["yyyymm"].duplicated().any():
        raise ValueError("monthly has duplicate months")
    for side in SIDES:
        held_months = set(holdings.loc[holdings["side"] == side, "yyyymm"])
        unmatched = len(held_months ^ set(monthly["yyyymm"]))
        if unmatched:
            raise ValueError(f"{unmatched} months are not in both monthly and the {side} side of holdings")
    totals = holdings.groupby(["yyyymm", "side"])["weight"].sum()
    wrong = int((~np.isclose(totals.to_numpy(dtype=float), 1.0, rtol=0.0, atol=1e-9)).sum())
    if wrong:
        raise ValueError(f"weights do not add up to 1 in {wrong} side-months")
    no_column = len(set(holdings["permno"]) - set(price_ret.columns))
    if no_column:
        raise ValueError(f"price_ret has no column for {no_column} held stocks")
    no_row = len(set(monthly["yyyymm"]) - set(price_ret.index))
    if no_row:
        raise ValueError(f"price_ret has no row for {no_row} holding months")


def _side_trades(held: dict, price_ret: pd.DataFrame, ends_as_cash: pd.DataFrame | None) -> tuple[list, int]:
    """(holding month, trade month, signed trades by stock) for one side, and the count of missing returns."""
    moves = []
    n_missing = 0
    for before, now in pairwise(sorted(held)):
        start = held[before]
        if ends_as_cash is not None:
            cash = ends_as_cash.loc[before].reindex(start.index, fill_value=False).astype(bool)
            start = start[~cash]
        growth = price_ret.loc[before, start.index].astype(float)
        n_missing += int(growth.isna().sum())
        drifted = start * (1.0 + growth.fillna(0.0))
        if now == add_months(before, 1):
            moves.append((now, before, held[now].sub(drifted, fill_value=0.0)))
        else:
            moves.append((now, before, -drifted))
            moves.append((now, add_months(now, -1), held[now]))
    return moves, n_missing


def _price_trades(moves: list, side: str, half_spread: pd.DataFrame) -> list[pd.DataFrame]:
    frames = []
    for month, trade_month, trade in moves:
        trade = trade[trade != 0.0]
        if trade_month in half_spread.index:
            paid = half_spread.loc[trade_month].reindex(trade.index).to_numpy(dtype=float)
        else:
            paid = np.full(len(trade), np.nan)
        frames.append(
            pd.DataFrame(
                {
                    "yyyymm": month,
                    "trade_month": trade_month,
                    "side": side,
                    "permno": trade.index,
                    "trade": trade.to_numpy(dtype=float),
                    "half_spread": paid,
                }
            )
        )
    return frames


def net_returns(
    monthly: pd.DataFrame,
    holdings: pd.DataFrame,
    price_ret: pd.DataFrame,
    half_spread: pd.DataFrame,
    rules: CostRules,
    ends_as_cash: pd.DataFrame | None = None,
    scale: float = 1.0,
) -> CostResult:
    """Turnover, trading costs and the return after costs, for every holding month.

    monthly (yyyymm, ret_ls) and holdings are the output of long_short_detail.
    The other tables are wide: price_ret is the return without dividends,
    half_spread the HALF-spread as a decimal, and ends_as_cash marks stocks
    whose delisting in that month pays cash. Such an exit is not a trade: it
    adds neither cost nor turnover. The first month is not charged for being
    built from cash. After a skipped month the old positions are sold and the
    new ones bought in full. scale multiplies the costs, not the turnover.
    """
    if not scale >= 0:
        raise ValueError("scale must not be negative")
    _check_holdings(monthly, holdings, price_ret)
    check_between("half_spread", half_spread, 0.0, rules.max_spread / 2)
    frames = []
    n_missing = 0
    for side in SIDES:
        rows = holdings[holdings["side"] == side]
        held = {int(month): group.set_index("permno")["weight"] for month, group in rows.groupby("yyyymm")}
        moves, missing = _side_trades(held, price_ret, ends_as_cash)
        frames += _price_trades(moves, side, half_spread)
        n_missing += missing
    trades = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=TRADE_COLUMNS[:-1])
    unpriced = trades.loc[trades["half_spread"].isna(), ["permno", "trade_month"]].drop_duplicates()
    if len(unpriced):
        raise ValueError(f"{len(unpriced)} traded stock-months have no half-spread")
    trades["cost"] = trades["trade"].abs() * trades["half_spread"] * scale

    out = monthly[["yyyymm", "ret_ls"]].sort_values("yyyymm", ignore_index=True)
    size = trades["trade"].abs()
    for side in SIDES:
        mine = trades["side"] == side
        for name, amount in ((f"to_{side}", 0.5 * size), (f"tc_{side}", trades["cost"])):
            total = amount[mine].groupby(trades.loc[mine, "yyyymm"]).sum()
            out[name] = total.reindex(out["yyyymm"]).fillna(0.0).to_numpy(dtype=float)
    out["ret_net"] = out["ret_ls"] - out["tc_long"] - out["tc_short"]
    out["built_from_cash"] = out.index == 0
    return CostResult(out[MONTHLY_COLUMNS], trades[TRADE_COLUMNS], n_missing)


def cost_summary(monthly: pd.DataFrame) -> dict:
    """Averages over the charged months (the month built from cash is left out).

    avg_spread_paid is the FULL spread, averaged over the trades: total cost
    divided by total one-sided turnover.
    """
    charged = monthly[~monthly["built_from_cash"].astype(bool)]
    cost = charged["tc_long"] + charged["tc_short"]
    turnover = float((charged["to_long"] + charged["to_short"]).sum())
    return {
        "n_months": len(charged),
        "avg_turnover_long": float(charged["to_long"].mean()),
        "avg_turnover_short": float(charged["to_short"].mean()),
        "avg_monthly_cost": float(cost.mean()),
        "avg_spread_paid": float(cost.sum()) / turnover if turnover > 0 else float("nan"),
    }
