# Built and tested on made-up data. Not part of version 1.
"""Checks shared by the cost code. Messages carry names and counts, never data values."""

import numpy as np
import pandas as pd


def check_between(name: str, table: pd.DataFrame, low: float, high: float) -> None:
    """Every value present must lie in [low, high]."""
    values = table.to_numpy(dtype=float)
    outside = int(((values < low) | (values > high)).sum())
    if outside:
        raise ValueError(f"{name} has {outside} values outside {low} to {high}")


def check_decimal(name: str, table: pd.DataFrame, limit: float) -> None:
    """Refuse a table that is probably in percent: no negative value, and a middle value within the limit."""
    values = table.to_numpy(dtype=float)
    values = values[~np.isnan(values)]
    negative = int((values < 0).sum())
    if negative:
        raise ValueError(f"{name} has {negative} negative values")
    if len(values) and np.median(values) > limit:
        raise ValueError(f"{name} looks like percent: half of its {len(values)} values are above {limit}")


def check_same_labels(**tables: pd.DataFrame) -> None:
    """All tables must have the same months and the same stock columns, in the same order."""
    names = list(tables)
    first = tables[names[0]]
    for name in names[1:]:
        if not tables[name].index.equals(first.index):
            raise ValueError(f"{name} and {names[0]} have different months")
        if not tables[name].columns.equals(first.columns):
            raise ValueError(f"{name} and {names[0]} have different stock columns")
    if first.index.has_duplicates or first.columns.has_duplicates:
        raise ValueError(f"{names[0]} has duplicate months or stock columns")
