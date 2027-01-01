"""The only way a whole-market case sees data: named series on one calendar, and lists of dated events."""

import numpy as np
import pandas as pd

from pot.market.spec import CALENDARS, MarketSpec

EVENT_COLUMNS = ["date", "known_from"]
POISON_EVENT_MOVE = pd.Timedelta(days=11)


def yyyymm(dates: pd.DatetimeIndex) -> np.ndarray:
    return dates.year.to_numpy(dtype=np.int64) * 100 + dates.month.to_numpy(dtype=np.int64)


def _check_calendar(calendar, frequency: str) -> None:
    if frequency not in CALENDARS:
        raise ValueError(f"frequency must be one of {list(CALENDARS)}")
    if not isinstance(calendar, pd.DatetimeIndex) or calendar.hasnans or len(calendar) == 0:
        raise ValueError("the table must be indexed by dates")
    if calendar.tz is not None or (calendar != calendar.normalize()).any():
        raise ValueError("the calendar must hold plain dates, without a time of day")
    if not (calendar.is_monotonic_increasing and calendar.is_unique):
        raise ValueError("the calendar must be increasing, with no date twice")
    if frequency == "monthly":
        number = calendar.year.to_numpy() * 12 + calendar.month.to_numpy()
        if (np.diff(number) != 1).any():
            raise ValueError("a monthly calendar needs exactly one date in every month")


def _checked_events(name: str, events: pd.DataFrame) -> pd.DataFrame:
    if not set(EVENT_COLUMNS) <= set(events.columns):
        raise ValueError(f"event list {name} needs the columns {EVENT_COLUMNS}")
    events = events[EVENT_COLUMNS].apply(pd.to_datetime)
    missing = int(events.isna().sum().sum())
    if missing:
        raise ValueError(f"event list {name} has {missing} missing dates")
    return events.sort_values(EVENT_COLUMNS, ignore_index=True)


class MarketData:
    """Named series on a full calendar. Read-only: every answer is a copy.

    The dates of the calendar are known in advance; the values are not. An
    event list has one row per event: its date, and known_from, the day it
    was announced. Scheduled meetings are known long before they happen, and
    a surprise one only on the day.
    """

    def __init__(self, table: pd.DataFrame, frequency: str, events: dict[str, pd.DataFrame] | None = None):
        _check_calendar(table.index, frequency)
        for column in table.columns:
            if not pd.api.types.is_numeric_dtype(table[column]):
                raise ValueError(f"{column} is not numeric")
            infinite = int(np.isinf(table[column].to_numpy(dtype=float)).sum())
            if infinite:
                raise ValueError(f"{column} has {infinite} infinite values")
        self._table = table.astype(float)
        self._events = {name: _checked_events(name, rows) for name, rows in (events or {}).items()}
        self.frequency = frequency

    @property
    def calendar(self) -> pd.DatetimeIndex:
        return self._table.index

    @property
    def series_names(self) -> tuple[str, ...]:
        return tuple(self._table.columns)

    @property
    def event_names(self) -> tuple[str, ...]:
        return tuple(self._events)

    def series(self, name: str) -> pd.Series:
        """One value per calendar date; empty where nothing is known."""
        if name not in self._table.columns:
            raise KeyError(name)
        return self._table[name].copy()

    def events(self, name: str) -> pd.DataFrame:
        if name not in self._events:
            raise KeyError(name)
        return self._events[name].copy()

    def replace(self, table: pd.DataFrame | None = None, events: dict | None = None) -> "MarketData":
        """The same data with another table or other event lists."""
        return MarketData(
            self._table if table is None else table, self.frequency, self._events if events is None else events
        )


def _table(data: MarketData) -> pd.DataFrame:
    return pd.DataFrame({name: data.series(name) for name in data.series_names}, index=data.calendar)


def _event_lists(data: MarketData) -> dict[str, pd.DataFrame]:
    return {name: data.events(name) for name in data.event_names}


def case_view(spec: MarketSpec, data: MarketData) -> MarketData:
    """What the case may see: the inputs its spec declares, each moved to the date it became known."""
    if data.frequency != spec.calendar:
        raise ValueError(f"the spec needs a {spec.calendar} calendar, the data is {data.frequency}")
    table = pd.DataFrame({need.name: data.series(need.name).shift(need.lag) for need in spec.series}, index=data.calendar)
    return MarketData(table, data.frequency, {name: data.events(name) for name in spec.events})


def cut_after(data: MarketData, cut) -> MarketData:
    """Everything known on the cut date: later values are empty, and events announced later are gone."""
    cut = pd.Timestamp(cut)
    table = _table(data)
    table.loc[table.index > cut] = np.nan
    events = {name: rows[rows["known_from"] <= cut] for name, rows in _event_lists(data).items()}
    return data.replace(table, events)


def poison_after(data: MarketData, cut, name: str) -> MarketData:
    """One input turned to garbage after the cut. Missing values stay missing.

    A series is turned upside down and blown up; an event list has its later
    announced events moved to other days.
    """
    cut = pd.Timestamp(cut)
    if name in data.event_names:
        events = _event_lists(data)
        rows = events[name]
        rows["date"] = rows["date"].where(rows["known_from"] <= cut, rows["date"] + POISON_EVENT_MOVE)
        return data.replace(events=events)
    table = _table(data)
    values = data.series(name)
    table[name] = values.where(table.index <= cut, -10.0 * values - 0.5)
    return data.replace(table)


def check_whole_months(calendar: pd.DatetimeIndex, max_missing_weekdays: int) -> None:
    """Refuse a daily calendar that starts or ends inside a month: its trading days would be miscounted."""
    first, last = calendar[0], calendar[-1]
    missing_first = len(pd.bdate_range(first.replace(day=1), first, inclusive="left"))
    missing_last = len(pd.bdate_range(last, last + pd.offsets.MonthEnd(0), inclusive="right"))
    for name, missing in (("first", missing_first), ("last", missing_last)):
        if missing > max_missing_weekdays:
            raise ValueError(f"the calendar lacks {missing} weekdays of its {name} month")
