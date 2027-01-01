"""From weights to returns. The engine owns the timing: a weight dated t earns the market's return of t+1."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from pot.market.data import yyyymm
from pot.market.spec import MarketSpec


@dataclass(frozen=True)
class MarketRun:
    """periods is indexed by the date a return is earned. Its columns are held (the weight
    decided one period earlier, signed so the paper's prediction is positive), market
    (buy and hold), strategy (held times market) and judged.

    monthly holds the same returns summed by calendar month: yyyymm, ret_ls (the
    judged series), strategy and market.

    w_bar and beta come from the paper's own years only and are used unchanged in every other year.
    """

    periods: pd.DataFrame
    monthly: pd.DataFrame
    w_bar: float
    beta: float


def own_year_constants(held: pd.Series, market: pd.Series, own: np.ndarray) -> tuple[float, float]:
    """The average weight, and the slope of the strategy's returns on the market's, over the own years."""
    if not own.any():
        raise ValueError("the strategy has no returns in the paper's own years")
    w, x = held.to_numpy(dtype=float)[own], market.to_numpy(dtype=float)[own]
    if np.ptp(x) == 0:
        raise ValueError("the market return does not vary in the paper's own years")
    d = x - x.mean()
    return float(w.mean()), float(d @ (w * x)) / float(d @ d)


def judged_series(held: pd.Series, market: pd.Series, judged: str, w_bar: float, beta: float) -> pd.Series:
    if judged == "excess":
        return held * market
    if judged == "timing":
        return (held - w_bar) * market
    if judged == "alpha":
        return held * market - beta * market
    raise ValueError("judged must be excess, timing or alpha")


def _whole_span(held: pd.Series, market: pd.Series) -> slice:
    """From the first to the last period that has both a weight and a return, with no hole inside."""
    complete = np.flatnonzero(held.notna() & market.notna())
    if len(complete) == 0:
        raise ValueError("no period has both a weight and a market return")
    span = slice(complete[0], complete[-1] + 1)
    for name, values in (("weight", held), ("market return", market)):
        holes = int(values.iloc[span].isna().sum())
        if holes:
            raise ValueError(f"{holes} periods without a {name} between the first and the last complete one")
    return span


def monthly_table(periods: pd.DataFrame, calendar: pd.DatetimeIndex) -> pd.DataFrame:
    """Returns summed by calendar month. A month counts only if every one of its dates has a return."""
    have = pd.Series(yyyymm(periods.index)).value_counts()
    need = pd.Series(yyyymm(calendar)).value_counts().reindex(have.index)
    table = periods[["judged", "strategy", "market"]].groupby(yyyymm(periods.index)).sum()
    table = table[(have == need).reindex(table.index)]
    return table.rename(columns={"judged": "ret_ls"}).rename_axis("yyyymm").reset_index()


def run_weights(spec: MarketSpec, weights: pd.Series, market: pd.Series) -> MarketRun:
    """The strategy's returns, given its weights and the market's excess return on the same dates."""
    held = spec.sign * weights.shift(1) + 0.0  # + 0.0 turns -0.0 into 0.0
    span = _whole_span(held, market)
    periods = pd.DataFrame({"held": held, "market": market}).iloc[span]
    year = periods.index.year.to_numpy()
    own = (year >= spec.sample_start_year) & (year <= spec.sample_end_year)
    w_bar, beta = own_year_constants(periods["held"], periods["market"], own)
    periods["strategy"] = periods["held"] * periods["market"]
    periods["judged"] = judged_series(periods["held"], periods["market"], spec.judged, w_bar, beta)
    return MarketRun(periods, monthly_table(periods, market.index), w_bar, beta)
