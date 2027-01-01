"""What the engine hands to the release gate: made-up portfolios and their costs."""

import numpy as np
import pandas as pd

from pot.costs.turnover import TRADE_COLUMNS, CostResult
from pot.data.months import add_months
from pot.vault.costs import Charged


def one_side(month, side, weights, first_permno):
    weights = np.asarray(weights, dtype=float)
    permnos = np.arange(first_permno, first_permno + len(weights))
    return pd.DataFrame({"yyyymm": month, "side": side, "permno": permnos, "weight": weights / weights.sum()})


def engine_tables(months, returns=None):
    """months: {yyyymm: (long weights, short weights)}. The monthly table a real engine run would give."""
    rng = np.random.default_rng(3)
    rows, held = [], []
    for month, (long, short) in months.items():
        sides = {"long": one_side(month, "long", long, 1), "short": one_side(month, "short", short, 1001)}
        ret = {side: float(rng.normal(0.01, 0.03)) for side in sides}
        row = {"yyyymm": month, "ret_long": ret["long"], "ret_short": ret["short"], "ret_ls": ret["long"] - ret["short"]}
        if returns is not None:
            row["ret_ls"] = returns[month]
        for side, table in sides.items():
            row[f"n_{side}"] = len(table) + 1  # one more stock was formed but had no return
            row[f"n_{side}_missing"] = 1
            row[f"n_eff_{side}"] = 1.0 / float((table["weight"] ** 2).sum())
            row[f"max_weight_{side}"] = float(table["weight"].max())
            held.append(table)
        rows.append(row)
    return pd.DataFrame(rows), pd.concat(held, ignore_index=True)


def even_costs(monthly, holdings, trade=0.1, half_spread=0.005):
    """As if the same amount of every held stock were traded in every month, at the same half-spread."""
    trades = holdings[["yyyymm", "side", "permno"]].assign(trade=trade, half_spread=half_spread, cost=trade * half_spread)
    trades["trade_month"] = [add_months(month, -1) for month in trades["yyyymm"]]
    source = pd.DataFrame("quotes", index=sorted(trades["trade_month"].unique()), columns=sorted(trades["permno"].unique()))
    return Charged(CostResult(monthly[["yyyymm"]], trades[TRADE_COLUMNS], 0), source)
