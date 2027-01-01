"""The registry of series: the names a market spec.yaml may declare under series and events.

Every return is a decimal and an excess return: the bill rate is taken off, as the engine expects of anything that
is traded or in the benchmark. rf is the bill rate itself.
"""

from collections.abc import Callable
from dataclasses import dataclass

import pandas as pd

from pot.public import events
from pot.public.layout import LayoutError, Section

Tables = dict[str, dict[str, Section]]  # source, then the name of the table
RETURN = "return less the bill rate, decimal"


@dataclass(frozen=True)
class Recipe:
    sources: tuple[str, ...]
    build: Callable[[Tables], pd.Series]


@dataclass(frozen=True)
class SeriesEntry:
    name: str
    about: str
    unit: str
    holdable: bool  # a return that a strategy can earn by holding something
    recipes: dict[str, Recipe]  # by the calendar of the series: daily, monthly or quarterly
    label: str = ""  # whose return it is, for what a strategy is built on
    advised_lag: int = 0  # periods until a value was published, as far as the source lets one tell


@dataclass(frozen=True)
class EventEntry:
    name: str
    about: str
    source: str | None  # None: computed
    build: Callable[[Tables], pd.DataFrame]


def _column(source: str, section: str, column: str) -> Recipe:
    def build(tables: Tables) -> pd.Series:
        table = tables[source][section].table
        if column not in table.columns:
            raise LayoutError(f"{source}: no column {column}")
        return table[column]

    return Recipe((source,), build)


def _less_bills(recipe: Recipe, bills: str) -> Recipe:
    """A total return with the bill rate of the same date taken off."""

    def build(tables: Tables) -> pd.Series:
        total = recipe.build(tables)
        return total - tables[bills]["factors"].table["RF"].reindex(total.index)

    return Recipe(tuple(dict.fromkeys((*recipe.sources, bills))), build)


def _decile(number: int, frequency: str) -> Recipe:
    """The portfolio at this place of the file, from the lowest past return (1) to the highest (10)."""
    source = f"french_momentum_{frequency}"

    def build(tables: Tables) -> pd.Series:
        table = tables[source]["value weighted"].table
        if not (table.columns[0].lower().startswith("lo") and table.columns[-1].lower().startswith("hi")):
            raise LayoutError(f"{source}: the portfolios do not run from low to high")
        return table.iloc[:, number - 1]

    return _less_bills(Recipe((source,), build), f"french_{frequency}")


def _spread_by_month(of: Callable[[pd.Series], pd.Series]) -> Recipe:
    """A number per month from the daily returns of the top less the bottom momentum portfolio."""
    source = "french_momentum_daily"

    def build(tables: Tables) -> pd.Series:
        table = tables[source]["value weighted"].table
        spread = (table.iloc[:, -1] - table.iloc[:, 0]).dropna()
        months = of(spread).groupby(spread.index + pd.offsets.MonthEnd(0)).sum()
        return months.iloc[1:]  # the file may start inside its first month

    return Recipe((source,), build)


MARKET_LABEL = "Ken French's market factor"
MOMENTUM_LABEL = "Ken French's ten momentum portfolios"
BOND_LABEL = "the long government bond return in Amit Goyal's file"

_GOYAL = {
    "gw_index": ("index", "level of the S&P 500 index", "index points", 0),
    "gw_d12": ("d12", "dividends of the index, sum of twelve months", "index points", 0),
    "gw_e12": ("e12", "earnings of the index, sum of twelve months; published after the quarter they cover", "index points", 3),
    "gw_bm": ("b/m", "book value over market value of the Dow Jones index", "ratio", 0),
    "gw_tbl": ("tbl", "three-month Treasury bill rate", "decimal a year", 0),
    "gw_aaa": ("aaa", "yield of the best-rated corporate bonds", "decimal a year", 0),
    "gw_baa": ("baa", "yield of middle-rated corporate bonds", "decimal a year", 0),
    "gw_lty": ("lty", "yield of long government bonds", "decimal a year", 0),
    "gw_ntis": ("ntis", "net share issues over market value", "ratio", 0),
    "gw_infl": ("infl", "consumer price inflation of the month; published in the month after", "decimal", 1),
    "gw_ltr": ("ltr", "total return of long government bonds", "decimal", 0),
    "gw_corpr": ("corpr", "total return of long corporate bonds", "decimal", 0),
    "gw_svar": ("svar", "sum of squared daily returns of the index in the month", "decimal squared", 0),
    "gw_spvw": ("crsp_spvw", "total return of the S&P 500 index", "decimal", 0),
}  # fmt: skip

_SERIES = [
    SeriesEntry("mkt", "the whole US stock market", RETURN, True,
                {"monthly": _column("french_monthly", "factors", "Mkt-RF"), "daily": _column("french_daily", "factors", "Mkt-RF")},
                MARKET_LABEL),
    SeriesEntry("rf", "the bill rate", "decimal a period", False,
                {"monthly": _column("french_monthly", "factors", "RF"), "daily": _column("french_daily", "factors", "RF")}),
    SeriesEntry("mkt_developed", "the stock markets of the developed countries, in dollars", RETURN, True,
                {"daily": _column("french_developed_daily", "factors", "Mkt-RF")},
                "Ken French's market factor of the developed countries"),
    *(SeriesEntry(f"mom{n}", f"momentum portfolio {n} of 10; 1 holds the worst past returns, 10 the best", RETURN, True,
                  {"monthly": _decile(n, "monthly"), "daily": _decile(n, "daily")}, MOMENTUM_LABEL) for n in range(1, 11)),
    SeriesEntry("wml_squares", "squared daily returns of momentum portfolio 10 less portfolio 1, added up over the month",
                "decimal squared", False, {"monthly": _spread_by_month(lambda day: day**2)}),
    SeriesEntry("wml_days", "trading days behind wml_squares", "days", False, {"monthly": _spread_by_month(lambda day: day * 0 + 1)}),
    SeriesEntry("bond", "long US government bonds", RETURN, True,
                {"monthly": _less_bills(_column("goyal", "monthly", "ltr"), "french_monthly")}, BOND_LABEL),
    SeriesEntry("oil", "change of the price of West Texas oil", "decimal", False, {"monthly": _column("goyal_all", "monthly", "wtexas")}),
    SeriesEntry("gw_ik", "investment over capital; quarterly, dated in the quarter's last month", "ratio", False,
                {"quarterly": _column("goyal", "quarterly", "ik")}, advised_lag=3),
    *(SeriesEntry(name, about, unit, False, {"monthly": _column("goyal", "monthly", column)}, advised_lag=lag)
      for name, (column, about, unit, lag) in _GOYAL.items()),
]  # fmt: skip
SERIES = {entry.name: entry for entry in _SERIES}


def _from_list(source: str, section: str) -> Callable[[Tables], pd.DataFrame]:
    return lambda tables: tables[source][section].table.reset_index(drop=True)


_EVENTS = (
    EventEntry("fomc", "last day of each scheduled meeting of the Open Market Committee", "fed_meetings", _from_list("fed_meetings", "scheduled")),
    EventEntry("fomc_unscheduled", "last day of each meeting held at short notice; known on that day only", "fed_meetings",
               _from_list("fed_meetings", "unscheduled")),
    EventEntry("jobs", "release days of the jobs report", "bls_releases", _from_list("bls_releases", "jobs")),
    EventEntry("cpi", "release days of consumer prices", "bls_releases", _from_list("bls_releases", "cpi")),
    EventEntry("ppi", "release days of producer prices", "bls_releases", _from_list("bls_releases", "ppi")),
    EventEntry("new_moon", "days of the new moon, in universal time", None, lambda tables: events.moons(events.NEW)),
    EventEntry("full_moon", "days of the full moon, in universal time", None, lambda tables: events.moons(events.FULL)),
)  # fmt: skip
EVENTS = {entry.name: entry for entry in _EVENTS}

# Names that end in a column of a file. What may stand in the place of the star is known once the file is there.
FAMILIES = {
    "ind30_": ("french_industries_30", "value weighted", "an industry of the US stock market, 30 in all", "Ken French's 30 industry portfolios"),
    "ind38_": ("french_industries_38", "value weighted", "an industry of the US stock market, 38 in all", "Ken French's 38 industry portfolios"),
    "ind49_": ("french_industries_49", "value weighted", "an industry of the US stock market, 49 in all", "Ken French's 49 industry portfolios"),
    "country_": ("french_countries", "dollar market returns", "the stock market of one country, in dollars", "Ken French's country portfolios"),
}  # fmt: skip


def find_series(name: str) -> SeriesEntry:
    """The entry of a name, or of a name such as country_Sweden that ends in a column of a file."""
    if name in SERIES:
        return SERIES[name]
    for prefix, (source, section, about, label) in FAMILIES.items():
        if name.startswith(prefix) and name != prefix:
            recipe = _less_bills(_column(source, section, name.removeprefix(prefix)), "french_monthly")
            return SeriesEntry(name, about, RETURN, True, {"monthly": recipe}, label)
    raise KeyError(name)


def find_events(name: str) -> EventEntry:
    return EVENTS[name]
