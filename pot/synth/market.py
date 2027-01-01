"""Seeded made-up whole-market data on a realistic trading calendar.

What is planted, all in daily returns:

- the market's excess return has mean `premium` and standard deviation DAILY_SD (1%, about 4.6% a month);
- "turn_of_month" adds TURN_PREMIUM (0.2%) on the last trading day of a month and the first three
  of the next, about 0.8% a month;
- "trend" adds a drift of plus or minus TREND_DRIFT (0.2%, about 4% a month) whose direction
  flips with probability TREND_SWITCH (once in 250 trading days on average);
- "none" adds nothing.

The same seed gives the same noise whatever is planted, so two markets can be subtracted.
"""

import numpy as np
import pandas as pd

from pot.market.api import trading_day_from_month_end, trading_day_of_month
from pot.market.data import MarketData

EFFECTS = ("none", "turn_of_month", "trend")
CLOSED = {(1, 1), (5, 30), (7, 4), (12, 25)}  # month and day
DAILY_SD = 0.01
DAILY_RF = 0.0001
TURN_PREMIUM = 0.002
TREND_DRIFT = 0.002
TREND_SWITCH = 1 / 250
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
    values = np.empty(n)
    level = rng.normal()
    for i, shock in enumerate(shocks):
        level = PREDICTOR_PERSISTENCE * level + shock
        values[i] = level
    return values


def _events(rng: np.random.Generator, calendar: pd.DatetimeIndex) -> pd.DataFrame:
    """Eight trading days a year, spread out, each announced a year ahead."""
    dates = []
    for year in sorted(set(calendar.year)):
        blocks = np.array_split(np.flatnonzero(calendar.year == year), EVENTS_PER_YEAR)
        dates += [calendar[int(rng.choice(block))] for block in blocks]
    dates = pd.DatetimeIndex(dates)
    return pd.DataFrame({"date": dates, "known_from": dates - EVENT_NOTICE})


def to_monthly(data: MarketData) -> MarketData:
    """Compound daily returns to months, dated on the last trading day. Other series keep their last value."""
    month = [data.calendar.year, data.calendar.month]
    rf, mkt = data.series("rf"), data.series("mkt")
    table = pd.DataFrame({name: data.series(name) for name in data.series_names}).groupby(month).nth(-1)
    cash = (1.0 + rf).groupby(month).prod().to_numpy()
    table["mkt"] = (1.0 + mkt + rf).groupby(month).prod().to_numpy() - cash
    table["rf"] = cash - 1.0
    return MarketData(table, "monthly", {name: data.events(name) for name in data.event_names})


def make_market(
    seed: int,
    start_year: int,
    end_year: int,
    frequency: str = "daily",
    effect: str = "none",
    effect_until: int | None = None,
    premium: float = 0.0,
    predictors: tuple[str, ...] = (),
    missing_share: float = 0.0,
    events: tuple[str, ...] = (),
) -> MarketData:
    """Series mkt and rf, plus the named predictors and event lists, none of which has to do with the market.

    effect_until, if given, is the last year in which the planted effect exists.
    missing_share is the share of dates on which a predictor has no value.
    """
    if effect not in EFFECTS:
        raise ValueError(f"effect must be one of {list(EFFECTS)}")
    rng = np.random.default_rng(seed)
    calendar = trading_calendar(start_year, end_year)
    n = len(calendar)
    market = rng.normal(0.0, DAILY_SD, n) + premium
    direction = np.where(np.cumsum(rng.random(n) < TREND_SWITCH) % 2 == 0, 1.0, -1.0)
    table = pd.DataFrame({"mkt": market, "rf": DAILY_RF}, index=calendar)
    if effect == "turn_of_month":
        blank = MarketData(table, "daily")
        extra = TURN_PREMIUM * ((trading_day_of_month(blank) <= 3) | (trading_day_from_month_end(blank) == 1))
    elif effect == "trend":
        extra = TREND_DRIFT * direction
    else:
        extra = np.zeros(n)
    planted = np.ones(n, dtype=bool) if effect_until is None else calendar.year <= effect_until
    table["mkt"] += np.where(planted, extra, 0.0)
    for name in predictors:
        table[name] = np.where(rng.random(n) < missing_share, np.nan, _persistent(rng, n))
    data = MarketData(table, "daily", {name: _events(rng, calendar) for name in events})
    return data if frequency == "daily" else to_monthly(data)
