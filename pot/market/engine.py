"""From weights to returns. The engine owns the timing: a weight dated t earns the return of t+1."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from pot.market.data import yyyymm
from pot.market.spec import MarketSpec


@dataclass(frozen=True)
class MarketRun:
    """held has one column per traded series: the weight decided one period earlier, signed
    so the paper's prediction is positive. It is indexed by the date the return is earned.

    periods, on the same dates, has the columns strategy (held times return, added over
    the traded series), benchmark and judged.

    monthly holds the same returns summed by calendar month: yyyymm, ret_ls (the
    judged series), strategy and benchmark.

    w_bar (by traded series) and beta come from the paper's own years only and are used
    unchanged in every other year.
    """

    held: pd.DataFrame
    periods: pd.DataFrame
    monthly: pd.DataFrame
    w_bar: dict[str, float]
    beta: float


def own_year_constants(
    held: pd.DataFrame, strategy: pd.Series, benchmark: pd.Series, own: np.ndarray
) -> tuple[dict[str, float], float]:
    """Each average weight, and the slope of the strategy's returns on the benchmark's, over the own years."""
    if not own.any():
        raise ValueError("the strategy has no returns in the paper's own years")
    x = benchmark.to_numpy(dtype=float)[own]
    if np.ptp(x) == 0:
        raise ValueError("the benchmark return does not vary in the paper's own years")
    d = x - x.mean()
    w_bar = {name: float(held[name].to_numpy(dtype=float)[own].mean()) for name in held.columns}
    return w_bar, float(d @ strategy.to_numpy(dtype=float)[own]) / float(d @ d)


def _whole_span(held: pd.DataFrame, returns: pd.DataFrame) -> slice:
    """From the first to the last period that has every weight and every return, with no hole inside."""
    complete = np.flatnonzero(held.notna().all(axis=1) & returns.notna().all(axis=1))
    if len(complete) == 0:
        raise ValueError("no period has both a weight and a return for every series")
    span = slice(complete[0], complete[-1] + 1)
    for name, table in (("weight", held), ("return", returns)):
        holes = int(table.iloc[span].isna().any(axis=1).sum())
        if holes:
            raise ValueError(f"{holes} periods without a {name} between the first and the last complete one")
    return span


def monthly_table(periods: pd.DataFrame, calendar: pd.DatetimeIndex) -> pd.DataFrame:
    """Returns summed by calendar month. A month counts only if every one of its dates has a return."""
    have = pd.Series(yyyymm(periods.index)).value_counts()
    need = pd.Series(yyyymm(calendar)).value_counts().reindex(have.index)
    table = periods[["judged", "strategy", "benchmark"]].groupby(yyyymm(periods.index)).sum()
    table = table[(have == need).reindex(table.index)]
    return table.rename(columns={"judged": "ret_ls"}).rename_axis("yyyymm").reset_index()


def return_names(spec: MarketSpec) -> list[str]:
    """The series whose returns the engine needs: traded first, then the rest of the benchmark."""
    return list(dict.fromkeys([*spec.traded, *(name for name, _ in spec.benchmark)]))


def run_weights(spec: MarketSpec, weights, returns) -> MarketRun:
    """The strategy's returns, given its weights and the excess returns on the same dates.

    Both are tables with one column per series; for a single series a plain Series will do.
    """
    if isinstance(weights, pd.Series):
        weights = weights.to_frame(spec.traded[0])
    if isinstance(returns, pd.Series):
        returns = returns.to_frame(spec.traded[0])
    traded = list(spec.traded)
    held = spec.sign * weights[traded].shift(1) + 0.0  # + 0.0 turns -0.0 into 0.0
    returns = returns[return_names(spec)]
    span = _whole_span(held, returns)
    held, earned = held.iloc[span], returns.iloc[span]
    strategy = (held * earned[traded]).sum(axis=1)
    benchmark = sum(weight * earned[name] for name, weight in spec.benchmark)
    year = held.index.year.to_numpy()
    own = (year >= spec.sample_start_year) & (year <= spec.sample_end_year)
    w_bar, beta = own_year_constants(held, strategy, benchmark, own)
    if spec.judged == "excess":
        judged = strategy
    elif spec.judged == "timing":
        judged = ((held - pd.Series(w_bar)) * earned[traded]).sum(axis=1)
    elif spec.judged == "alpha":
        judged = strategy - beta * benchmark
    else:
        raise ValueError("judged must be excess, timing or alpha")
    periods = pd.DataFrame({"strategy": strategy, "benchmark": benchmark, "judged": judged})
    return MarketRun(held, periods, monthly_table(periods, returns.index), w_bar, beta)
