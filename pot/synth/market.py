"""Seeded made-up whole-market data on a realistic trading calendar.

What is planted, all in daily returns:

- the excess return of the market, and of any further return series, has mean `premium` and
  standard deviation DAILY_SD (1%, about 4.6% a month), and the series are unrelated;
- "turn_of_month" adds TURN_PREMIUM (0.2%) on the last trading day of a month and the first three
  of the next, about 0.8% a month;
- "trend" adds a drift of plus or minus TREND_DRIFT (0.2%, about 4% a month) whose direction
  flips with probability TREND_SWITCH (once in 250 trading days on average);
- "volatility" alternates calm and wild spells, with CALM (half) and WILD (one and a half) times
  the usual standard deviation, switching as the trend does, and adds STEADY_PREMIUM (0.08%) in
  both, so a return per unit of risk is there to be had by holding more in calm spells;
- "none" adds nothing.

An effect is planted in every return series, each with its own spells.

The same seed gives the same noise whatever is planted, so two markets can be subtracted.
"""

import numpy as np
import pandas as pd

from pot.market.api import trading_day_from_month_end, trading_day_of_month
from pot.market.data import MarketData

EFFECTS = ("none", "turn_of_month", "trend", "volatility")
CLOSED = {(1, 1), (5, 30), (7, 4), (12, 25)}  # month and day
DAILY_SD = 0.01
DAILY_RF = 0.0001
TURN_PREMIUM = 0.002
TREND_DRIFT = 0.002
TREND_SWITCH = 1 / 250
CALM, WILD = 0.5, 1.5
STEADY_PREMIUM = 0.0008
PREDICTOR_PERSISTENCE = 0.99
EVENTS_PER_YEAR = 8
EVENT_NOTICE = pd.Timedelta(days=365)


def trading_calendar(start_year: int, end_year: int) -> pd.DatetimeIndex:
    """Every weekday of these years except four fixed holidays."""
    days = pd.bdate_range(f"{start_year}-01-01", f"{end_year}-12-31")
    closed = [(month, day) in CLOSED for month, day in zip(days.month, days.day)]
    return pd.DatetimeIndex(days[~np.array(closed)], freq=None)


def _persistent(rng: np.random.Generator, n: int) -> np.ndarray:
    """A slow-moving series with mean 0 and standard deviation 1, unrelated to the market."""
    shocks = rng.normal(0.0, np.sqrt(1.0 - PREDICTOR_PERSISTENCE**2), n)
    fresh = shocks / (1.0 - PREDICTOR_PERSISTENCE)
    fresh[0] = PREDICTOR_PERSISTENCE * rng.normal() + shocks[0]
    # An exponential average is the recursion level = persistence * level + shock.
    return pd.Series(fresh).ewm(alpha=1.0 - PREDICTOR_PERSISTENCE, adjust=False).mean().to_numpy()


def _events(rng: np.random.Generator, calendar: pd.DatetimeIndex) -> pd.DataFrame:
    """Eight trading days a year, spread out, each announced a year ahead."""
    dates = []
    for year in sorted(set(calendar.year)):
        blocks = np.array_split(np.flatnonzero(calendar.year == year), EVENTS_PER_YEAR)
        dates += [calendar[int(rng.choice(block))] for block in blocks]
    dates = pd.DatetimeIndex(dates)
    return pd.DataFrame({"date": dates, "known_from": dates - EVENT_NOTICE})


def _excess_return(rng: np.random.Generator, calendar: pd.DatetimeIndex, effect: str, planted: np.ndarray) -> np.ndarray:
    """One return series without its premium."""
    n = len(calendar)
    noise = rng.normal(0.0, DAILY_SD, n)
    first_state = np.cumsum(rng.random(n) < TREND_SWITCH) % 2 == 0
    if effect == "turn_of_month":
        blank = MarketData(pd.DataFrame(index=calendar), "daily")
        turn = (trading_day_of_month(blank) <= 3) | (trading_day_from_month_end(blank) == 1)
        return noise + np.where(planted & turn, TURN_PREMIUM, 0.0)
    if effect == "trend":
        return noise + np.where(planted, np.where(first_state, TREND_DRIFT, -TREND_DRIFT), 0.0)
    if effect == "volatility":
        return np.where(planted, noise * np.where(first_state, CALM, WILD) + STEADY_PREMIUM, noise)
    return noise


def to_monthly(data: MarketData, returns: tuple[str, ...] = ("mkt",)) -> MarketData:
    """Compound daily excess returns to months, dated on the last trading day. Other series keep their last value."""
    month = [data.calendar.year, data.calendar.month]
    rf = data.series("rf")
    table = pd.DataFrame({name: data.series(name) for name in data.series_names}).groupby(month).nth(-1)
    cash = (1.0 + rf).groupby(month).prod().to_numpy()
    for name in returns:
        table[name] = (1.0 + data.series(name) + rf).groupby(month).prod().to_numpy() - cash
    table["rf"] = cash - 1.0
    return MarketData(table, "monthly", {name: data.events(name) for name in data.event_names})


def add_premium(data: MarketData, premiums: dict[str, float]) -> MarketData:
    """The same data with a constant added to the named return series."""
    table = pd.DataFrame({name: data.series(name) for name in data.series_names})
    for name, premium in premiums.items():
        table[name] += premium
    return data.replace(table)


def make_market(
    seed: int,
    start_year: int,
    end_year: int,
    frequency: str = "daily",
    effect: str = "none",
    effect_until: int | None = None,
    premium: float | dict[str, float] = 0.0,
    predictors: tuple[str, ...] = (),
    missing_share: float = 0.0,
    events: tuple[str, ...] = (),
    returns: tuple[str, ...] = (),
) -> MarketData:
    """Excess returns mkt and the further ones named in returns, the bill rate rf, and the named
    predictors and event lists, which have nothing to do with any return.

    premium is one daily number for every return series, or a number for each by name.
    effect_until, if given, is the last year in which the planted effect exists.
    missing_share is the share of dates on which a predictor has no value.
    """
    if effect not in EFFECTS:
        raise ValueError(f"effect must be one of {list(EFFECTS)}")
    rng = np.random.default_rng(seed)
    calendar = trading_calendar(start_year, end_year)
    n = len(calendar)
    planted = np.ones(n, dtype=bool) if effect_until is None else calendar.year.to_numpy() <= effect_until
    names = ("mkt", *returns)
    premiums = premium if isinstance(premium, dict) else dict.fromkeys(names, premium)
    table = pd.DataFrame({"mkt": _excess_return(rng, calendar, effect, planted), "rf": DAILY_RF}, index=calendar)
    for number, name in enumerate(returns, start=1):
        # Their own random numbers, so that adding a series changes no other.
        table[name] = _excess_return(np.random.default_rng([seed, number]), calendar, effect, planted)
    for name in predictors:
        table[name] = np.where(rng.random(n) < missing_share, np.nan, _persistent(rng, n))
    data = add_premium(MarketData(table, "daily", {name: _events(rng, calendar) for name in events}), premiums)
    return data if frequency == "daily" else to_monthly(data, names)
