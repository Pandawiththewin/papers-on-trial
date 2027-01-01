"""What every parser shares: the error it raises, and the checks on a table of dated numbers."""

from dataclasses import dataclass

import numpy as np
import pandas as pd


class LayoutError(ValueError):
    """A file is not laid out as expected. The message names a place or a column, never a value."""


@dataclass(frozen=True)
class Section:
    """One table of a file. Its index holds dates: days, month ends or year ends."""

    name: str
    table: pd.DataFrame


def dated(labels: list[str], where: str) -> tuple[pd.DatetimeIndex, str]:
    """Dates written yyyymmdd, yyyymm or yyyy, and the kind of table they make. A month or a year is dated on its last day."""
    formats = {8: ("%Y%m%d", "daily"), 6: ("%Y%m", "monthly"), 4: ("%Y", "annual")}
    widths = {len(label) for label in labels}
    if len(widths) != 1 or not widths <= set(formats):
        raise LayoutError(f"{where}: the dates are not all written the same way")
    form, kind = formats[widths.pop()]
    try:
        dates = pd.DatetimeIndex(pd.to_datetime(labels, format=form))
    except ValueError:
        raise LayoutError(f"{where}: a date is not written year, month, day") from None
    if kind != "daily":
        dates = dates + (pd.offsets.MonthEnd(0) if kind == "monthly" else pd.offsets.YearEnd(0))
    if not (dates.is_monotonic_increasing and dates.is_unique):
        raise LayoutError(f"{where}: the dates do not rise one after the other")
    return pd.DatetimeIndex(dates, freq=None), kind


def from_percent(table: pd.DataFrame, where: str, missing: tuple[float, ...] = (-99.99, -999.0)) -> pd.DataFrame:
    """Percent turned into decimals, and the provider's codes for "missing" turned into empty values."""
    table = table.mask(table.isin(missing))
    largest = np.nanmax(np.abs(table.to_numpy(dtype=float)), initial=0.0)
    if len(table) >= 250 and largest < 1.0:
        raise LayoutError(f"{where}: the returns do not look like percent")
    return table / 100.0
