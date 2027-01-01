"""Seeded made-up stand-ins for the public files that trading costs need before the quote era."""

import numpy as np
import pandas as pd

from pot.costs.rules import load_cost_rules
from pot.data.months import month_range

MEASURES = ["BidAskSpread", "RealizedVol", "IdioVol3F"]
SIGNAL_COLUMNS = ["permno", "yyyymm", *MEASURES]
ROW_MISSING = 0.03  # stock-months left out of the file
VALUE_MISSING = 0.05  # single values left empty
TYPICAL_SPREAD = 0.02
MONTHLY_INFLATION = 0.003


def make_public_signals(panel: pd.DataFrame, seed: int) -> pd.DataFrame:
    """One row per stock-month of a monthly panel, in the long layout of the public file.

    BidAskSpread is a high-low estimate of the FULL spread, wider for small
    stocks. RealizedVol is the standard deviation of the month's daily
    returns, and IdioVol3F the same for the part the market does not
    explain. All three are decimals. Some rows and values are missing.
    """
    rng = np.random.default_rng([seed, 2])
    rows = panel[["permno", "yyyymm"]].reset_index(drop=True)
    stock, permnos = pd.factorize(rows["permno"])
    size = (panel["mthprc"].abs() * panel["shrout"]).reset_index(drop=True)
    relative_size = (size / size.groupby(rows["yyyymm"]).transform("median")).to_numpy()

    spread = TYPICAL_SPREAD * relative_size**-0.3 * np.exp(rng.normal(0.0, 0.3, len(rows)))
    typical_vol = rng.uniform(0.01, 0.035, len(permnos))
    vol = np.clip(typical_vol[stock] * np.exp(rng.normal(0.0, 0.25, len(rows))), 0.003, 0.15)
    values = {
        "BidAskSpread": np.clip(spread, 0.001, 0.25),
        "RealizedVol": vol,
        "IdioVol3F": vol * rng.uniform(0.6, 0.95, len(rows)),
    }
    for name in MEASURES:
        rows[name] = np.where(rng.random(len(rows)) < VALUE_MISSING, np.nan, values[name])
    return rows[rng.random(len(rows)) >= ROW_MISSING].reset_index(drop=True)


def make_price_level(months) -> pd.Series:
    """A price index that rises a little every month, by yyyymm.

    It covers every month from the first to the last of months and of the
    base month in the cost rules.
    """
    wanted = [*months, load_cost_rules().deflator_base_month]
    covered = month_range(min(wanted), max(wanted))
    level = 100.0 * (1.0 + MONTHLY_INFLATION) ** np.arange(len(covered))
    return pd.Series(level, index=pd.Index(covered, name="yyyymm"), name="price_level")
