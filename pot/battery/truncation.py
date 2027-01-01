"""Truncation test: a signal must not change when later data is removed."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from pot.battery.accounts import known_by
from pot.data.accounts import AccountsSource, panel_accounts
from pot.data.view import PanelView
from pot.trial.spec import CaseSpec


@dataclass(frozen=True)
class TruncationReport:
    """Counts only, so the report is safe to show when run on licensed data."""

    cuts_checked: int
    cuts_failed: int
    cells_changed: int

    @property
    def passed(self) -> bool:
        return self.cuts_failed == 0


def count_changed(full: pd.DataFrame, part: pd.DataFrame, cut: int, tolerance: float = 1e-12) -> int:
    """How many cells up to the cut month differ between the full-data signal and the cut-data signal."""
    earlier = full.loc[full.index <= cut]
    # Compare every row either side has: a row missing from one side counts as empty, not as equal.
    index = part.index.union(earlier.index)
    columns = part.columns.union(full.columns)
    expected = earlier.reindex(index=index, columns=columns).to_numpy(dtype=float)
    actual = part.reindex(index=index, columns=columns).to_numpy(dtype=float)
    both_missing = np.isnan(expected) & np.isnan(actual)
    close = np.abs(expected - actual) <= tolerance
    return int((~(both_missing | close)).sum())


def _view(panel: pd.DataFrame, spec: CaseSpec | None, accounts: AccountsSource | None) -> PanelView:
    return PanelView(panel, None if spec is None else panel_accounts(spec, accounts, panel))


def check_truncation(
    compute_signal,
    panel: pd.DataFrame,
    cut_months,
    tolerance: float = 1e-12,
    spec: CaseSpec | None = None,
    accounts: AccountsSource | None = None,
) -> TruncationReport:
    """Recompute the signal on data cut at each month and compare with the full-data signal.

    This catches a signal that uses later rows of the data it is handed. It
    cannot catch code that reaches data some other way (a file, a global, a
    cache); the lint check and the review cover that.

    A case that declares accounts needs its spec and the accounts here. The
    cut then also removes every accounting record that the case's timing rule
    had not made usable by the cut month, and the case's tables are built
    again from what is left. So this tests the engine's timing as well.
    """
    cuts = [int(cut) for cut in cut_months]
    if not cuts:
        raise ValueError("no cut months given")
    if max(cuts) >= int(panel["yyyymm"].max()):
        raise ValueError("every cut month must be before the panel's last month")
    full = compute_signal(_view(panel.copy(), spec, accounts))  # a copy, in case the signal code edits its input
    uses_accounts = spec is not None and spec.accounts is not None
    failed = 0
    changed = 0
    for cut in cuts:
        known = known_by(accounts, spec, cut) if uses_accounts else None
        part = compute_signal(_view(panel[panel["yyyymm"] <= cut], spec, known))
        differing = count_changed(full, part, cut, tolerance)
        if differing:
            failed += 1
            changed += differing
    return TruncationReport(cuts_checked=len(cuts), cuts_failed=failed, cells_changed=changed)
