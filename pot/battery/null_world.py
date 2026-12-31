"""Null-world test: a strategy must not look good, or bad, where there is nothing to find."""

import math
from dataclasses import dataclass

import numpy as np

from pot.stats.se import series_stats
from pot.synth.world import make_world
from pot.trial.runner import run_case

DEFAULT_SEEDS = range(1, 31)


@dataclass(frozen=True)
class NullWorldReport:
    seeds: int
    mean_t: float

    @property
    def bound(self) -> float:
        """Three standard errors of the average of this many independent t-statistics."""
        return 3.0 / math.sqrt(self.seeds)

    @property
    def passed(self) -> bool:
        """False also when mean_t is nan, which happens when some world gave no t-statistic."""
        return abs(self.mean_t) <= self.bound


def check_null_world(case_dir, seeds=DEFAULT_SEEDS, n_stocks: int = 300, n_months: int = 240) -> NullWorldReport:
    """Average the strategy's plain t-statistic over synthetic worlds with no planted effect."""
    seeds = list(seeds)
    if not seeds:
        raise ValueError("no seeds given")
    t_values = []
    for seed in seeds:
        world = make_world(seed=seed, n_stocks=n_stocks, n_months=n_months, premium_sd=0.0)
        returns = run_case(case_dir, world)["ret_ls"]
        t_values.append(series_stats(returns, lags=0).t_plain)  # lags only affect the robust t
    return NullWorldReport(seeds=len(seeds), mean_t=float(np.mean(t_values)))
