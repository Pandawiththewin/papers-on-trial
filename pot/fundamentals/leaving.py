# Built and tested on made-up data. Not part of version 1.
"""The form in which aggregate reports may leave a locked area.

Counts leave as the release program's own stock-count bands, and shares with
two decimals. A year with fewer stocks than the smallest band is left out.
"""

import pandas as pd

from pot.vault.report import STOCK_BANDS

SMALLEST = min(STOCK_BANDS)
UNDER_SMALLEST = f"under {SMALLEST}"


def band(count: int) -> str:
    reached = [smallest for smallest in STOCK_BANDS if smallest <= count]
    return STOCK_BANDS[max(reached)] if reached else UNDER_SMALLEST


def share(value: float) -> float:
    return round(float(value), 2)


def years(by_year: pd.DataFrame, stock_columns: list[str]) -> dict:
    """The yearly table with whole numbers as bands and decimal ones as shares, and how many years were left out.

    A year stays only if every one of the stock columns reaches the smallest band.
    """
    enough = (by_year[stock_columns] >= SMALLEST).all(axis=1)
    shares = {name: pd.api.types.is_float_dtype(by_year[name]) for name in by_year.columns}
    rows = {
        str(year): {name: share(value) if shares[name] else band(value) for name, value in row.items()}
        for year, row in by_year[enough].to_dict("index").items()
    }
    return {"years": rows, "years_left_out": int((~enough).sum())}
