"""The data of one case: exactly the series and events its spec declares, built from the files on this computer."""

from dataclasses import dataclass

import pandas as pd

from pot.market.data import MarketData
from pot.market.engine import return_names
from pot.market.spec import MarketSpec
from pot.public.series import EventEntry, SeriesEntry, Tables, find_events, find_series
from pot.public.sources import SOURCES
from pot.public.store import Copy, load


class PublicDataError(ValueError):
    """The spec asks for something the public files do not give."""


@dataclass(frozen=True)
class CaseData:
    data: MarketData
    copies: tuple[Copy, ...]  # the files it was built from
    labels: tuple[str, ...]  # whose returns are traded
    notices: tuple[str, ...]  # lags shorter than advised


def _entries(spec: MarketSpec) -> tuple[dict[str, SeriesEntry], dict[str, EventEntry]]:
    series, events = {}, {}
    for need in spec.series:
        try:
            series[need.name] = find_series(need.name)
        except KeyError:
            raise PublicDataError(f"no public series is called {need.name}") from None
    for name in spec.events:
        try:
            events[name] = find_events(name)
        except KeyError:
            raise PublicDataError(f"no public list of events is called {name}") from None
    for name in return_names(spec):
        if not series[name].holdable:
            raise PublicDataError(f"{name} is not a return that can be held, so it cannot be traded or in the benchmark")
    return series, events


def _frequency(entry: SeriesEntry, calendar: str) -> str:
    """A daily case may also use monthly inputs. A monthly case cannot use daily ones."""
    order = ("daily", "monthly", "quarterly")
    for frequency in order[order.index(calendar) :]:
        if frequency in entry.recipes:
            return frequency
    raise PublicDataError(f"{entry.name} exists only on a daily calendar")


def sources_of(spec: MarketSpec) -> tuple[str, ...]:
    """The sources a case needs, so that they can be downloaded first."""
    series, events = _entries(spec)
    names = [source for entry in series.values() for source in entry.recipes[_frequency(entry, spec.calendar)].sources]
    names += [entry.source for entry in events.values() if entry.source]
    return tuple(dict.fromkeys(names))


def _on_calendar(values: pd.Series, frequency: str, calendar: pd.DatetimeIndex) -> pd.Series:
    """Daily values stand on their own day. A value for a month stands on the month's last date of the calendar."""
    if frequency != "daily":
        last = pd.Series(calendar, index=calendar.to_period("M")).groupby(level=0).last()
        values = values.copy()
        values.index = pd.DatetimeIndex(last.reindex(values.index.to_period("M")).to_numpy())
        values = values[values.index.notna()]
    return values.reindex(calendar)


def _calendar(returns: dict[str, pd.Series], frequency: str) -> pd.DatetimeIndex:
    """The dates of the returns. Where two of them overlap they must have the same dates, or a day's return would be lost."""
    dates = [values.dropna().index for values in returns.values()]
    first, last = max(index[0] for index in dates), min(index[-1] for index in dates)
    if first > last:
        raise PublicDataError("the returns the case needs have no time in common")
    inside = [index[(index >= first) & (index <= last)] for index in dates]
    if not all(index.equals(inside[0]) for index in inside):
        raise PublicDataError("the returns the case needs do not have the same dates")
    return pd.DatetimeIndex(inside[0], freq=None)


def case_data(spec: MarketSpec, folder, last: str | pd.Timestamp) -> CaseData:
    """Nothing dated after last is in the answer, and no event announced after it."""
    last = pd.Timestamp(last)
    series, event_entries = _entries(spec)
    tables: Tables = {}
    copies: list[Copy] = []
    for name in sources_of(spec):
        found, tables[name] = load(SOURCES[name], folder)
        copies += found
    frequencies = {name: _frequency(entry, spec.calendar) for name, entry in series.items()}
    values = {name: entry.recipes[frequencies[name]].build(tables) for name, entry in series.items()}
    traded = return_names(spec)
    if any(frequencies[name] != spec.calendar for name in traded):
        raise PublicDataError(f"a traded series does not exist on a {spec.calendar} calendar")
    calendar = _calendar({name: values[name] for name in traded}, spec.calendar)
    calendar = calendar[calendar <= last]
    events = {name: entry.build(tables) for name, entry in event_entries.items()}
    for name, rows in events.items():
        # A year without a list would look like a year without events, so the calendar keeps to the years of the list.
        years = rows["date"].dt.year
        if name != "fomc_unscheduled":
            calendar = calendar[(calendar.year >= years.min()) & (calendar.year <= years.max())]
    if len(calendar) == 0:
        raise PublicDataError("no dates are left for this case")
    table = pd.DataFrame({name: _on_calendar(values[name], frequencies[name], calendar) for name in values}, index=calendar)
    events = {name: rows[rows["known_from"] <= last] for name, rows in events.items()}
    labels = tuple(dict.fromkeys(series[name].label for name in spec.traded))
    notices = tuple(
        f"{need.name} is used {need.lag} periods after its date; {series[need.name].advised_lag} are advised"
        for need in spec.series
        if need.lag < series[need.name].advised_lag and frequencies[need.name] != "daily" and spec.calendar != "daily"
    )
    return CaseData(MarketData(table, spec.calendar, events), tuple(copies), labels, notices)


def market_data(spec: MarketSpec, folder, last: str | pd.Timestamp = "2025-12-31") -> MarketData:
    """What pot.market needs to run a case: exactly the series and the events its spec declares."""
    return case_data(spec, folder, last).data
