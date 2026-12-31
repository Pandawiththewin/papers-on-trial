"""Poison test: results up to a month must not change when later data is garbage."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from pot.data.months import add_months
from pot.trial.runner import run_case

RETURN_COLUMN = "mthret"
PRICE_COLUMNS = ("mthprc", "shrout")
POISON_COLUMNS = (RETURN_COLUMN, *PRICE_COLUMNS)


@dataclass(frozen=True)
class PoisonReport:
    """Counts only, so the report is safe to show when run on licensed data."""

    cuts_checked: int
    columns_checked: int
    rows_compared: int
    failures: int  # (cut, column) pairs where something changed
    cells_changed: int

    @property
    def passed(self) -> bool:
        """Comparing no rows at all proves nothing, so it is not a pass."""
        return self.failures == 0 and self.rows_compared > 0


def poison_after(panel: pd.DataFrame, cut: int, column: str) -> pd.DataFrame:
    """A copy of the panel with one column turned to garbage in every month after the cut.

    Rows and missing values stay where they are. The garbage reverses the
    order of the stocks, because garbage that kept the order (a constant
    multiple, say) would go unnoticed by a signal that only ranks.
    """
    later = panel["yyyymm"] > cut
    values = panel[column]
    if column == RETURN_COLUMN:
        garbage = -10.0 * values - 0.5
    else:
        garbage = 0.001 / (1.0 + values.abs())  # positive, and far below any real price or share count
    return panel.assign(**{column: values.where(~later, garbage)})


def _cells_changed(clean: pd.DataFrame, poisoned: pd.DataFrame, last_month: int) -> tuple[int, int]:
    """Rows compared and cells that differ, up to and including last_month."""
    a = clean[clean["yyyymm"] <= last_month].set_index("yyyymm")
    b = poisoned[poisoned["yyyymm"] <= last_month].set_index("yyyymm")
    months = a.index.union(b.index)
    x = a.reindex(months).to_numpy(dtype=float)
    y = b.reindex(months).to_numpy(dtype=float)
    return len(months), int((~((x == y) | (np.isnan(x) & np.isnan(y)))).sum())


def check_poison(case_dir, panel: pd.DataFrame, cut_months) -> PoisonReport:
    """Run the whole case on clean and on poisoned data and compare the results.

    The result row of month m holds portfolios formed at m-1 and returns
    earned in m, so rows up to the cut use nothing later than the cut. When
    a price or share column is poisoned, the row after the cut must hold
    too: its portfolios were formed at the cut and its returns are clean.
    Without that row a one-month peek at prices or weights would go unseen.
    A one-month peek at returns is invisible here (that row's own returns
    are garbage); the truncation test covers it.
    """
    cuts = [int(cut) for cut in cut_months]
    if not cuts:
        raise ValueError("no cut months given")
    if max(cuts) >= int(panel["yyyymm"].max()):
        raise ValueError("every cut month must be before the panel's last month")
    clean = run_case(case_dir, panel.copy())  # a copy, in case the signal code edits its input
    rows = failures = changed = 0
    for cut in cuts:
        for column in POISON_COLUMNS:
            poisoned = run_case(case_dir, poison_after(panel, cut, column))
            last_month = cut if column == RETURN_COLUMN else add_months(cut, 1)
            compared, differing = _cells_changed(clean, poisoned, last_month)
            rows += compared
            failures += differing > 0
            changed += differing
    return PoisonReport(
        cuts_checked=len(cuts),
        columns_checked=len(POISON_COLUMNS),
        rows_compared=rows,
        failures=failures,
        cells_changed=changed,
    )
