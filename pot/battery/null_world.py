"""Null-world test: a strategy must not look good, or bad, where there is nothing to find."""

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from pot.data.accounts import AccountsSource, prepare_accounts
from pot.fundamentals.rules import load_fundamentals_rules
from pot.stats.se import series_stats
from pot.synth.accounts import make_accounts
from pot.synth.world import make_world
from pot.trial.runner import run_case
from pot.trial.spec import AccountsSpec, load_spec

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


def null_accounts(world: pd.DataFrame, seed: int, declared: AccountsSpec | None = None) -> AccountsSource:
    """Made-up accounts for a made-up world. They are drawn without looking at a single return or price.

    declared: the accounts section of the case's spec. Items the made-up
    accounts do not hold by themselves are added.
    """
    more = {} if declared is None else {"annual_items": declared.annual, "quarterly_items": declared.quarterly}
    made = make_accounts(world, seed, **more)
    return prepare_accounts(made.annual, made.quarterly, made.history, world, load_fundamentals_rules(), tiers=(1,))


def check_null_world(case_dir, seeds=DEFAULT_SEEDS, n_stocks: int = 300, n_months: int = 240) -> NullWorldReport:
    """Average the strategy's plain t-statistic over synthetic worlds with no planted effect.

    A case that declares accounts gets new ones in every world, unrelated to
    the returns. The bound stays the same: the worlds are independent of each
    other, and returns are independent from month to month, so a t-statistic
    has a spread of about one however long the accounts stay the same.
    """
    seeds = list(seeds)
    if not seeds:
        raise ValueError("no seeds given")
    declared = load_spec(Path(case_dir) / "spec.yaml").accounts
    t_values = []
    for seed in seeds:
        world = make_world(seed=seed, n_stocks=n_stocks, n_months=n_months, premium_sd=0.0)
        returns = run_case(case_dir, world, null_accounts(world, seed, declared) if declared else None)["ret_ls"]
        t_values.append(series_stats(returns, lags=0).t_plain)  # lags only affect the robust t
    return NullWorldReport(seeds=len(seeds), mean_t=float(np.mean(t_values)))
