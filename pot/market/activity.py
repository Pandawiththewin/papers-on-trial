"""How often a whole-market strategy trades, and the trading cost that would eat its return."""

from dataclasses import dataclass

import numpy as np

from pot.market.data import yyyymm
from pot.market.engine import MarketRun
from pot.market.rules import MarketRules
from pot.market.spec import MarketSpec
from pot.stats.params import VerdictParams
from pot.stats.windows import GAP, IN_SAMPLE, POST_PUB, window_labels


@dataclass(frozen=True)
class WindowActivity:
    periods: int
    position_changes: int
    turnover_per_period: float  # average absolute change of the weights, added up; nan in an empty window
    break_even_cost: float  # judged return per unit traded, one way; nan when nothing was traded


@dataclass(frozen=True)
class ChangeScreen:
    count: int
    minimum: int

    @property
    def passed(self) -> bool:
        return self.count >= self.minimum


def window_activity(
    spec: MarketSpec, run: MarketRun, rules: MarketRules, params: VerdictParams
) -> dict[str, WindowActivity]:
    """Trading in the paper's own years, the gap and after publication.

    A change belongs to the first period in which the new weight is held. A date
    counts once however many weights change on it; turnover adds over the series.
    Entering the very first position is not counted, as for stock strategies.
    """
    labels = window_labels(
        yyyymm(run.periods.index),
        spec.sample_start_year,
        spec.sample_end_year,
        spec.publication_year,
        params.data_end,
    )
    held = run.held.to_numpy(dtype=float)
    judged = run.periods["judged"].to_numpy(dtype=float)
    moves = np.abs(np.diff(held, axis=0, prepend=held[:1]))
    moves[moves <= rules.position_change_tolerance] = 0.0
    traded = moves.sum(axis=1)
    windows = {}
    for window in (IN_SAMPLE, GAP, POST_PUB):
        inside = labels == window
        n, turnover = int(inside.sum()), float(traded[inside].sum())
        windows[window] = WindowActivity(
            periods=n,
            position_changes=int((traded[inside] > 0).sum()),
            turnover_per_period=turnover / n if n else float("nan"),
            break_even_cost=float(judged[inside].sum()) / turnover if turnover > 0 else float("nan"),
        )
    return windows


def position_change_screen(spec: MarketSpec, run: MarketRun, rules: MarketRules, params: VerdictParams) -> ChangeScreen:
    """Design spec, section 4: a market paper needs enough position changes after publication."""
    count = window_activity(spec, run, rules, params)[POST_PUB].position_changes
    return ChangeScreen(count, rules.min_position_changes)
