"""Truncation test: a signal must not change when later data is removed."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from pot.data.view import PanelView


@dataclass(frozen=True)
class TruncationReport:
    """Counts only, so the report is safe to show when run on licensed data."""

    cuts_checked: int
    cuts_failed: int
    cells_changed: int

    @property
    def passed(self) -> bool:
        return self.cuts_failed == 0


def check_truncation(compute_signal, panel: pd.DataFrame, cut_months, tolerance: float = 1e-12) -> TruncationReport:
    """Recompute the signal on data cut at each month and compare with the full-data signal."""
    full = compute_signal(PanelView(panel))
    failed = 0
    changed = 0
    for cut in cut_months:
        part = compute_signal(PanelView(panel[panel["yyyymm"] <= cut]))
        columns = part.columns.union(full.columns)
        expected = full.loc[full.index <= cut].reindex(index=part.index, columns=columns).to_numpy(dtype=float)
        actual = part.reindex(columns=columns).to_numpy(dtype=float)
        both_missing = np.isnan(expected) & np.isnan(actual)
        close = np.abs(expected - actual) <= tolerance
        differing = int((~(both_missing | close)).sum())
        if differing:
            failed += 1
            changed += differing
    return TruncationReport(cuts_checked=len(list(cut_months)), cuts_failed=failed, cells_changed=changed)
