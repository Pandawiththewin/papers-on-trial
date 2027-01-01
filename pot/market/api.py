"""Helpers for the signal code of whole-market cases. The only pot module such code may import.

A weight dated t is held over the period after t, so a calendar rule usually
asks about the next trading day: ahead=1 gives the answer for that day, on
today's row. This is not look-ahead, because the calendar is known in advance.
"""

import numpy as np
import pandas as pd

from pot.market.data import MarketData

__all__ = [
    "trading_day_of_month", "trading_day_from_month_end", "day_of_week", "month_of_year",
    "days_to_event", "days_since_event", "hold_from_month_end",
]  # fmt: skip

def _ahead(data: MarketData, values, ahead: int) -> pd.Series:
    if ahead < 0:
        raise ValueError("ahead must be zero or more")
    return pd.Series(np.asarray(values, dtype=float), index=data.calendar).shift(-ahead)


def _by_month(data: MarketData):
    return pd.Series(0, index=data.calendar).groupby([data.calendar.year, data.calendar.month])


def trading_day_of_month(data: MarketData, ahead: int = 0) -> pd.Series:
    """1 for the first trading day of the month, 2 for the second, and so on."""
    return _ahead(data, _by_month(data).cumcount() + 1, ahead)


def trading_day_from_month_end(data: MarketData, ahead: int = 0) -> pd.Series:
    """1 for the last trading day of the month, 2 for the one before it, and so on."""
    return _ahead(data, _by_month(data).cumcount(ascending=False) + 1, ahead)


def day_of_week(data: MarketData, ahead: int = 0) -> pd.Series:
    """0 for Monday to 6 for Sunday."""
    return _ahead(data, data.calendar.day_of_week, ahead)


def month_of_year(data: MarketData, ahead: int = 0) -> pd.Series:
    """1 for January to 12 for December."""
    return _ahead(data, data.calendar.month, ahead)


def _event_positions(data: MarketData, name: str) -> list[tuple[int, int]]:
    """(row of the event, first row on which it is known) for every event inside the calendar."""
    events = data.events(name)
    events = events[events["date"] >= data.calendar[0]]
    rows = data.calendar.searchsorted(events["date"])
    known = data.calendar.searchsorted(events["known_from"])
    return [(int(row), int(start)) for row, start in zip(rows, known) if row < len(data.calendar)]


def _distance(data: MarketData, positions: np.ndarray, ahead: int, direction: int) -> pd.Series:
    days = np.arange(len(data.calendar)) + ahead
    distance = direction * (positions - days)
    distance[days >= len(data.calendar)] = np.nan
    return pd.Series(np.where(np.isfinite(distance), distance, np.nan), index=data.calendar)


def days_to_event(data: MarketData, name: str, ahead: int = 0) -> pd.Series:
    """Periods until the next event, 0 on the day itself, using only events already announced on the row's date.

    An event on a closed day counts on the next trading day. Empty when no coming event is known.
    """
    if ahead < 0:
        raise ValueError("ahead must be zero or more")
    following = np.full(len(data.calendar), np.inf)
    for row, known in _event_positions(data, name):
        span = slice(known, max(row - ahead + 1, 0))
        following[span] = np.minimum(following[span], row)
    return _distance(data, following, ahead, 1)


def days_since_event(data: MarketData, name: str, ahead: int = 0) -> pd.Series:
    """Periods since the last event, 0 on the day itself, using only events already announced on the row's date."""
    if ahead < 0:
        raise ValueError("ahead must be zero or more")
    latest = np.full(len(data.calendar), -np.inf)
    for row, known in _event_positions(data, name):
        span = slice(max(known, row - ahead, 0), None)
        latest[span] = np.maximum(latest[span], row)
    return _distance(data, latest, ahead, -1)


def hold_from_month_end(data: MarketData, values: pd.Series) -> pd.Series:
    """The value on each month's last trading day, kept until the next month's last trading day."""
    return values.where(trading_day_from_month_end(data) == 1).ffill()
