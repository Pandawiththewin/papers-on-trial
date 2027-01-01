"""Poison test: results up to a month must not change when later data is garbage."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from pot.battery.accounts import poisoned_after
from pot.data.accounts import AccountsSource
from pot.data.months import add_months
from pot.trial.runner import run_case
from pot.trial.spec import load_spec

EARNED_COLUMN = "mthret"  # the return the portfolios earn
RETURN_COLUMNS = (EARNED_COLUMN, "mthretx")
POSITIVE_COLUMNS = ("mthprc", "shrout", "mthvol")
FLAG_COLUMN = "mthdelflg"
POISON_COLUMNS = (*RETURN_COLUMNS, *POSITIVE_COLUMNS, FLAG_COLUMN)


@dataclass(frozen=True)
class PoisonReport:
    """Counts only, so the report is safe to show when run on licensed data."""

    cuts_checked: int
    columns_checked: int  # monthly columns and declared accounting items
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
    multiple, say) would go unnoticed by a signal that only ranks. A yes/no
    flag is turned round: every Y becomes N and every N becomes Y.
    """
    later = panel["yyyymm"] > cut
    values = panel[column]
    if column in RETURN_COLUMNS:
        garbage = -10.0 * values - 0.5
    elif column == FLAG_COLUMN:
        garbage = values.replace({"Y": "N", "N": "Y"})
    else:
        garbage = 0.001 / (1.0 + values.abs())  # positive, and far below any real price, share count or volume
    return panel.assign(**{column: values.where(~later, garbage)})


def _cells_changed(clean: pd.DataFrame, poisoned: pd.DataFrame, last_month: int) -> tuple[int, int]:
    """Rows compared and cells that differ, up to and including last_month."""
    a = clean[clean["yyyymm"] <= last_month].set_index("yyyymm")
    b = poisoned[poisoned["yyyymm"] <= last_month].set_index("yyyymm")
    months = a.index.union(b.index)
    x = a.reindex(months).to_numpy(dtype=float)
    y = b.reindex(months).to_numpy(dtype=float)
    return len(months), int((~((x == y) | (np.isnan(x) & np.isnan(y)))).sum())


def check_poison(case_dir, panel: pd.DataFrame, cut_months, accounts: AccountsSource | None = None) -> PoisonReport:
    """Run the whole case on clean and on poisoned data and compare the results.

    The result row of month m holds portfolios formed at m-1 and returns
    earned in m, so rows up to the cut use nothing later than the cut. When
    any column but mthret is poisoned, the row after the cut must hold too:
    its portfolios were formed at the cut and its returns are clean. Without
    that row a one-month peek at prices or weights would go unseen. A
    one-month peek at mthret is invisible here (that row's own returns are
    garbage); the truncation test covers it.

    Each accounting item the case declares is poisoned in turn as well, in the
    records the case could not use by the cut. Prices and returns are then
    clean, so the row after the cut must hold here too.
    """
    cuts = [int(cut) for cut in cut_months]
    if not cuts:
        raise ValueError("no cut months given")
    if max(cuts) >= int(panel["yyyymm"].max()):
        raise ValueError("every cut month must be before the panel's last month")
    spec = load_spec(Path(case_dir) / "spec.yaml")
    items = () if spec.accounts is None else spec.accounts.annual + spec.accounts.quarterly
    clean = run_case(case_dir, panel.copy(), accounts)  # a copy, in case the signal code edits its input
    rows = failures = changed = 0
    for cut in cuts:
        results = []  # each with the last month that must not have changed
        for column in POISON_COLUMNS:
            poisoned = run_case(case_dir, poison_after(panel, cut, column), accounts)
            results.append((poisoned, cut if column == EARNED_COLUMN else add_months(cut, 1)))
        for item in items:
            poisoned = run_case(case_dir, panel.copy(), poisoned_after(accounts, spec, cut, item))
            results.append((poisoned, add_months(cut, 1)))
        for poisoned, last_month in results:
            compared, differing = _cells_changed(clean, poisoned, last_month)
            rows += compared
            failures += differing > 0
            changed += differing
    return PoisonReport(
        cuts_checked=len(cuts),
        columns_checked=len(POISON_COLUMNS) + len(items),
        rows_compared=rows,
        failures=failures,
        cells_changed=changed,
    )
