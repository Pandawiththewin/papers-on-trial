"""Can a new release be combined with earlier ones of the same paper to expose one stock?

Two reports of nearly the same portfolio differ by a few stocks. Subtract them
and the rest cancels. The rule used here: a difference between two releases is
itself a portfolio, so it must pass the same concentration rules as a portfolio,
unless the rounding of the released numbers already hides every stock in it.

What is compared is what both reports give away about the paper's own years: an
average over months, so each stock counts with its total weight over the months.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from pot.vault.rules import ReleaseRules

SAME = 1e-10  # weights closer than this are equal


@dataclass(frozen=True)
class Release:
    """One release as the ledger remembers it."""

    cells: pd.DataFrame  # yyyymm, permno, weight (long positive, short negative)
    precision: float


def _matrix(releases) -> tuple[np.ndarray, np.ndarray]:
    """One row per release, one column per (month, stock); each row is what the released mean averages.

    Also returns the stock of each column.
    """
    columns = []
    for release in releases:
        months = release.cells["yyyymm"].nunique()
        weights = release.cells.set_index(["yyyymm", "permno"])["weight"].astype(float) / max(months, 1)
        columns.append(weights)
    table = pd.concat(columns, axis=1).fillna(0.0)
    return table.to_numpy().T, table.index.get_level_values("permno").to_numpy()


def _per_stock(cells: np.ndarray, stocks: np.ndarray) -> np.ndarray:
    return pd.Series(np.abs(cells)).groupby(stocks).sum().to_numpy()


def _pair_exposes(new: Release, old: Release, rules: ReleaseRules) -> bool:
    (a, b), stocks = _matrix([new, old])
    months_new, months_old = new.cells["yyyymm"].nunique(), old.cells["yyyymm"].nunique()
    if months_new == 0 or months_old == 0:
        return False
    # Undo the averaging before subtracting: totals of common months cancel, averages would not.
    difference = a * months_new / months_old - b
    difference[np.abs(difference) < SAME] = 0.0
    size = _per_stock(difference, stocks)
    total = size.sum()
    if total == 0.0:
        return False  # the same portfolio again tells nobody anything new
    if min(new.precision, old.precision) / size.max() >= rules.min_recovery_error:
        return False
    return total**2 / (size**2).sum() < rules.min_effective or size.max() / total > rules.max_weight


def _together_expose(releases, rules: ReleaseRules) -> bool:
    """The same question for any mix of several releases, such as A + B - C.

    For each stock, find the mix of releases that is most about that stock: the
    share of the mix's squared weights that sits in it. That is the largest
    eigenvalue of a small matrix. A share near 1 means the stock is isolated.
    """
    rows, stocks = _matrix(releases)
    length = np.linalg.norm(rows, axis=1)
    rows = rows[length > 0] / length[length > 0, None]
    if len(rows) < 2:
        return False
    values, vectors = np.linalg.eigh(rows @ rows.T)
    keep = values > 1e-10 * values[-1]
    whiten = vectors[:, keep] / np.sqrt(values[keep])  # mixes of releases that are unrelated to each other
    basis = whiten.T @ rows
    precision = min(release.precision for release in releases)
    order = np.argsort(stocks, kind="stable")
    starts = np.flatnonzero(np.r_[True, np.diff(stocks[order]) != 0])
    for columns in np.split(order, starts[1:]):
        part = basis[:, columns]
        shares, mixes = np.linalg.eigh(part @ part.T)
        alone = (rows[:, columns] ** 2).sum(axis=1).max()
        if shares[-1] <= rules.max_combined_share or shares[-1] <= alone + rules.combined_share_gain:
            continue
        mix = whiten @ mixes[:, -1]
        in_stock = np.abs(mix @ rows[:, columns]).sum()
        noise = 0.5 * precision * (np.abs(mix) / length[length > 0]).sum()
        if noise / in_stock < rules.min_recovery_error:
            return True
    return False


def _only_months_of(release: Release, other: Release) -> Release:
    cells = release.cells
    return Release(cells[cells["yyyymm"].isin(other.cells["yyyymm"].unique())], release.precision)


def exposes_a_stock(new: Release, earlier, rules: ReleaseRules, monthly: bool = False) -> bool:
    """monthly: the new release publishes every month, so a reader can drop the months an
    earlier release did not cover before subtracting. Those months must not hide a difference."""
    earlier = list(earlier)
    if any(_pair_exposes(_only_months_of(new, old) if monthly else new, old, rules) for old in earlier):
        return True
    return bool(earlier) and _together_expose([*earlier, new], rules)
