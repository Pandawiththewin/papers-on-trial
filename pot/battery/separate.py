"""Each stock on its own: a signal value may depend only on that stock's own history.

Not on another stock's data, not on its stock number, not on its position in
the table. One stock that can change what happens to the others could turn the
whole portfolio round, month by month, and so spell out its returns.

The test: split the stocks into two random halves. For each half, build a panel
that holds only that half, with every stock's complete history moved to the
number of another stock of the half, and recompute the signal. Every value must
be exactly the one the same history had in the full panel. The other half is
gone, so nothing in it can have mattered; every number and position has
changed, so neither can they. Exchanging numbers alone would not be enough: a
rank, or a stock recognised by its history, comes out the same.
"""

import copy
import random
from dataclasses import dataclass

import numpy as np
import pandas as pd

from pot.data.accounts import CaseAccounts
from pot.data.view import PanelView

DEFAULT_HALVES = 3
DRAWS = 1000


class CannotBeHalved(ValueError):
    """Random halves of this panel cannot both cover its calendar. That says nothing about any paper."""


@dataclass(frozen=True)
class Half:
    panel: pd.DataFrame
    names: dict[int, int]  # a stock's number in the full panel -> the number its history has here


@dataclass(frozen=True)
class SeparateReport:
    """Counts only, so the report is safe to show when run on licensed data."""

    runs: int
    runs_failed: int
    values_compared: int  # values of the full signal, each compared once per split
    cells_changed: int

    @property
    def passed(self) -> bool:
        """An empty signal follows every rule and proves nothing, so it is not a pass."""
        return self.runs_failed == 0 and self.values_compared > 0


def _spans(panel: pd.DataFrame) -> pd.DataFrame:
    """The first and last month of each stock."""
    return panel.groupby("permno")["yyyymm"].agg(["min", "max"])


def check_can_be_halved(panel: pd.DataFrame) -> None:
    """Raise CannotBeHalved unless the stocks can be split into two halves that both reach the first and last month.

    That takes two stocks in the first month, two in the last, and two for each half.
    """
    spans = _spans(panel)
    first, last = (spans["min"] == spans["min"].min()).sum(), (spans["max"] == spans["max"].max()).sum()
    if len(spans) < 4 or first < 2 or last < 2:
        raise CannotBeHalved("the panel cannot be halved: too few stocks, or too few in its first or last month")


def _draw(spans: pd.DataFrame, rng) -> tuple[list, list]:
    """Two random halves that both reach from the panel's first month to its last, so the calendar stays the same."""
    stocks = [int(permno) for permno in spans.index]
    first, last = spans["min"].min(), spans["max"].max()
    for _ in range(DRAWS):
        rng.shuffle(stocks)
        halves = stocks[: len(stocks) // 2], stocks[len(stocks) // 2 :]
        if all(spans["min"].loc[half].min() == first and spans["max"].loc[half].max() == last for half in halves):
            return halves
    raise CannotBeHalved("the panel cannot be halved: no draw gave two halves that cover its months")


def half_panels(panel: pd.DataFrame, halves: int, rng):
    """For each random split, the panel of one half and then of the other. rng needs a shuffle method."""
    check_can_be_halved(panel)
    spans = _spans(panel)
    for _ in range(halves):
        for stocks in _draw(spans, rng):
            # The stocks are in random order, so moving each history one place on is a random exchange.
            names = dict(zip(stocks, stocks[1:] + stocks[:1]))
            part = panel[panel["permno"].isin(stocks)]
            part = part.assign(permno=part["permno"].map(names).astype("int64"))
            yield Half(part.sort_values(["permno", "yyyymm"], ignore_index=True), names)


def count_moved(full: pd.DataFrame, part: pd.DataFrame, names: dict[int, int]) -> int:
    """How many values did not follow their history. A month or stock missing on one side counts as empty."""
    index = full.index.union(part.index)
    expected = full.reindex(index=index, columns=list(names)).to_numpy(dtype=float)
    actual = part.reindex(index=index, columns=list(names.values())).to_numpy(dtype=float)
    return int((~((expected == actual) | (np.isnan(expected) & np.isnan(actual)))).sum())


def check_separate(
    compute_signal, panel: pd.DataFrame, halves: int = DEFAULT_HALVES, seed: int = 0, accounts: CaseAccounts | None = None
) -> SeparateReport:
    """accounts: the case's own, on the panel's months and stocks. Each stock's columns move with its history."""
    if halves < 1:
        raise ValueError("at least one random half is needed")
    full = compute_signal(PanelView(panel.copy(), copy.deepcopy(accounts)))  # copies, in case the signal code edits its input
    changed = []
    for half in half_panels(panel, halves, random.Random(seed)):
        own = None if accounts is None else accounts.moved(half.names)
        changed.append(count_moved(full, compute_signal(PanelView(half.panel, own)), half.names))
    return SeparateReport(
        runs=len(changed),
        runs_failed=sum(count > 0 for count in changed),
        values_compared=halves * int(full.notna().to_numpy().sum()),
        cells_changed=sum(changed),
    )
