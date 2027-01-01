"""Can a new release be combined with earlier ones, of any paper, to expose one stock?

Two reports of nearly the same portfolio differ by a few stocks. Subtract them
and the rest cancels. The rule used here: a difference between two releases is
itself a portfolio, so it must pass the same concentration rules as a portfolio,
unless the rounding of the released numbers already hides every stock in it.

A check release gives away averages over the paper's own years, so each stock
counts with its total weight over the months. A sealed release gives away every
month: a reader can take any of its months alone, or average those that another
release covers.

A sealed release also gives away its trading costs, as totals over blocks of
months. Two papers can have returns too close to tell apart and still differ by
the cost of one thinly traded stock, so the totals are compared as well.
"""

from dataclasses import dataclass
from functools import cached_property

import numpy as np
import pandas as pd

from pot.vault.rules import ReleaseRules

SAME = 1e-10  # weights closer than this are equal
CELL = ["yyyymm", "permno"]
PIECE = 100_000  # columns of the large table held in memory at once


@dataclass(frozen=True)
class Release:
    """One release as the ledger remembers it."""

    cells: pd.DataFrame  # yyyymm, permno, weight (long positive, short negative)
    precision: float  # of the released average
    monthly: bool = False  # a sealed release: every month in cells was published

    def months(self) -> frozenset:
        return frozenset(self.cells["yyyymm"].unique())

    def only(self, months) -> "Release":
        """What a reader gets by averaging only these months of a monthly series."""
        if self.months() <= months:
            return self
        return Release(self.cells[self.cells["yyyymm"].isin(months)], self.precision, self.monthly)


def _precision(releases) -> float:
    """How finely the averages are known. Published months are each rounded by themselves, and the errors average out."""
    finest = min(release.precision for release in releases)
    if all(release.monthly for release in releases):
        finest /= np.sqrt(max(len(release.months()) for release in releases))
    return finest


def _concentrated(sizes: pd.Series, by, precision: float, rules: ReleaseRules) -> bool:
    """Whether any group of a difference portfolio's absolute weights shows a single stock too clearly."""
    groups = sizes.groupby(by)
    total, largest, squares = groups.sum(), groups.max(), (sizes**2).groupby(by).sum()
    held = total > 0.0  # the same portfolio again tells nobody anything new
    total, largest, squares = total[held], largest[held], squares[held]
    readable = precision / largest < rules.min_recovery_error
    narrow = (total**2 / squares < rules.min_effective) | (largest / total > rules.max_weight)
    return bool((readable & narrow).any())


def _pair_exposes(new: Release, old: Release, rules: ReleaseRules) -> bool:
    if new.monthly:
        new = new.only(old.months())
    if old.monthly:
        old = old.only(new.months())
    if new.cells.empty or old.cells.empty:
        return False
    # Totals over the months, not averages: totals of common months cancel, averages would not.
    # In units of the old average, because that is what the precision refers to.
    count = len(old.months())
    both = pd.merge(new.cells, old.cells, on=CELL, how="outer", suffixes=("_new", "_old")).fillna(0.0)
    for sign in (1.0, -1.0):  # a paper with the opposite sign publishes the same portfolio with a minus
        difference = both["weight_new"] - sign * both["weight_old"]
        in_total = (difference / count).where(difference.abs() / count >= SAME, 0.0).abs()
        per_stock = in_total.groupby(both["permno"]).sum()
        if _concentrated(per_stock, np.zeros(len(per_stock)), _precision([new, old]), rules):
            return True
        if new.monthly and old.monthly:
            by_month = difference.where(difference.abs() >= SAME, 0.0).abs()
            if _concentrated(by_month, both["yyyymm"], 10.0**-rules.return_decimals, rules):
                return True
    return False


def _together_expose(releases, rules: ReleaseRules, precision: float) -> bool:
    """The same question for any mix of several releases, such as A + B - C.

    For each stock, find the mix of releases that is most about that stock: the
    share of the mix's squared weights that sits in it. That is the largest
    eigenvalue of a small matrix. A share near 1 means the stock is isolated.
    """
    releases = [release for release in releases if (release.cells["weight"] != 0.0).any()]
    if len(releases) < 2:
        return False
    # One row per release, scaled to length 1; what is averaged is spread evenly over the release's months.
    weights = [release.cells["weight"].to_numpy(dtype=float) / len(release.months()) for release in releases]
    length = np.array([np.linalg.norm(weight) for weight in weights])
    row = np.repeat(np.arange(len(releases)), [len(weight) for weight in weights])
    stock = np.concatenate([release.cells["permno"].to_numpy(dtype=np.int64) for release in releases])
    month = np.concatenate([release.cells["yyyymm"].to_numpy(dtype=np.int64) for release in releases])
    value = np.concatenate([weight / size for weight, size in zip(weights, length)])
    names, column = np.unique(stock * 1_000_000 + month, return_inverse=True)  # one column per stock and month, by stock
    order = np.argsort(column, kind="stable")
    row, column, value = row[order], column[order], value[order]
    owner = names // 1_000_000

    def table(first, last):
        """Releases by columns first..last-1. In pieces, because the whole table can be too large for the memory."""
        part = slice(*np.searchsorted(column, [first, last]))
        cells = np.zeros((len(releases), last - first))
        cells[row[part], column[part] - first] = value[part]
        return cells

    pieces = [(first, min(first + PIECE, len(names))) for first in range(0, len(names), PIECE)]
    products = sum(cells @ cells.T for cells in (table(*piece) for piece in pieces))
    values, vectors = np.linalg.eigh(products)
    keep = values > 1e-10 * values[-1]
    whiten = vectors[:, keep] / np.sqrt(values[keep])  # mixes of releases that are unrelated to each other
    bound = np.concatenate([((whiten.T @ table(*piece)) ** 2).sum(axis=0) for piece in pieces])
    starts = np.flatnonzero(np.r_[True, np.diff(owner) != 0])
    ends = np.r_[starts[1:], len(owner)]
    # No share is larger than this sum, and few stocks have a large one.
    for number in np.flatnonzero(np.add.reduceat(bound, starts) > rules.max_combined_share):
        cells = table(starts[number], ends[number])
        part = whiten.T @ cells
        shares, mixes = np.linalg.eigh(part @ part.T)
        alone = (cells**2).sum(axis=1).max()
        if shares[-1] <= rules.max_combined_share or shares[-1] <= alone + rules.combined_share_gain:
            continue
        mix = whiten @ mixes[:, -1]
        in_stock = np.abs(mix @ cells).sum()
        noise = 0.5 * precision * (np.abs(mix) / length).sum()
        if noise / in_stock < rules.min_recovery_error:
            return True
    return False


def _split_months(release: Release) -> dict:
    return {month: Release(cells, release.precision, True) for month, cells in release.cells.groupby("yyyymm")}


def _groups(new: Release, earlier):
    """The sets of releases a reader could mix, each with the precision of its numbers.

    A monthly series can be averaged over the months of any check release, so it is
    cut to those months first; and any single month of several series can be mixed.
    """
    checks = [release for release in earlier if not release.monthly]
    series = [release for release in earlier if release.monthly]
    windows = {release.months() for release in checks} if new.monthly else {new.months()}
    if new.monthly and series:
        windows.add(new.months())
    for window in windows:
        group = [release.only(window) for release in [*series, new] if release.monthly]
        group += [release for release in [*checks, new] if not release.monthly and release.months() & window]
        yield group, _precision(group)
    if new.monthly and series:
        alone = [_split_months(release) for release in [*series, new]]
        for month in new.months():
            yield [months[month] for months in alone if month in months], None


def exposes_a_stock(new: Release, earlier, rules: ReleaseRules) -> bool:
    earlier = list(earlier)
    if any(_pair_exposes(new, old, rules) for old in earlier):
        return True
    unit = 10.0**-rules.return_decimals
    return bool(earlier) and any(
        _together_expose(group, rules, unit if precision is None else precision) for group, precision in _groups(new, earlier)
    )


@dataclass(frozen=True)
class CostRelease:
    """What one sealed release told about trading costs, as the ledger remembers it.

    A block's total is a sum over stock-months of the amount traded times half the spread. So it is to spreads
    what a released average is to returns: a known mix of unknown numbers.
    """

    cells: pd.DataFrame  # yyyymm, permno, amount (traded, both directions), cost; the released months only
    blocks: tuple[tuple[int, ...], ...]  # the months of each released total
    precision: float  # of a total

    @cached_property
    def _parts(self) -> list[pd.DataFrame]:
        return [self.cells[self.cells["yyyymm"].isin(block)] for block in self.blocks]

    def cover(self, months: frozenset) -> frozenset:
        """The months of the smallest sum of whole blocks that holds all its cost in these months."""
        return frozenset(month for block in self.blocks if not months.isdisjoint(block) for month in block)

    def cells_over(self, months: frozenset) -> pd.DataFrame:
        """The cells behind that sum."""
        parts = [part for part, block in zip(self._parts, self.blocks) if not months.isdisjoint(block)]
        return pd.concat(parts) if parts else self.cells.iloc[:0]


def _common_spans(new: CostRelease, old: CostRelease) -> set[frozenset]:
    """The shortest stretches of the new release that a reader can hold against whole blocks of the old one."""
    spans = set()
    for block in new.blocks:
        span = frozenset(block)
        while (theirs := old.cover(span)) and (wider := new.cover(theirs)) != span:
            span = wider
        if theirs:
            spans.add(span)
    return spans


def _cost_pair_exposes(new: CostRelease, old: CostRelease, span: frozenset, rules: ReleaseRules) -> bool:
    """Whether the difference of two totals is mostly one stock's cost, and tells its spread closely enough.

    The same portfolio with the opposite sign has the same costs, so one subtraction is all there is to try.
    """
    both = pd.merge(new.cells_over(span), old.cells_over(span), on=CELL, how="outer", suffixes=("_new", "_old")).fillna(0.0)
    cost = (both["cost_new"] - both["cost_old"]).groupby(both["permno"]).sum().abs()
    cost = cost.where(cost >= SAME, 0.0)
    if not cost.sum() > 0.0:
        return False
    shares = cost / cost.sum()
    narrow = 1.0 / (shares**2).sum() < rules.min_effective or shares.max() > rules.max_weight
    amount = (both["amount_new"] - both["amount_old"]).abs().groupby(both["permno"]).sum()
    # The stock's half-spread is its part of the difference divided by the amount traded.
    readable = min(new.precision, old.precision) < rules.min_recovery_error * amount[cost.idxmax()]
    return bool(narrow and readable)


def costs_expose_a_stock(new: CostRelease, earlier, rules: ReleaseRules) -> bool:
    """Can the new totals be combined with those of earlier sealed releases to expose what one stock cost to trade?"""
    earlier = list(earlier)
    spans = set()
    for old in earlier:
        common = _common_spans(new, old)
        if any(_cost_pair_exposes(new, old, span, rules) for span in common):
            return True
        spans |= common
    for span in spans:  # any mix of several totals, by the amounts traded
        told = [release for release in (*earlier, new) if release.cover(span)]
        group = [Release(release.cells_over(span).rename(columns={"amount": "weight"}), release.precision) for release in told]
        longest = max(len(release.cover(span)) for release in told)
        if _together_expose(group, rules, min(release.precision for release in told) / longest):
            return True
    return False
