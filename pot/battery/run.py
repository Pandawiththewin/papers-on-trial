"""Run every look-ahead check on one case."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from pot.battery.lint import lint_case
from pot.battery.null_world import check_null_world
from pot.battery.poison import check_poison
from pot.battery.separate import check_separate
from pot.battery.truncation import check_truncation
from pot.data.accounts import AccountsSource, panel_accounts
from pot.data.months import month_range
from pot.trial.runner import load_signal_function
from pot.trial.spec import load_spec

N_CUTS = 12
MAY = 5
OTHER_STOCKS = (
    "a signal value may use only that stock's own history; a paper that needs other stocks' data, such as an "
    "industry average or a rank across stocks, declares that step in its spec and the engine applies it, "
    "which is not built yet"
)


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: str  # "pass", "FAIL" or "skipped"
    detail: str = ""

    def line(self) -> str:
        return f"{self.name}: {self.status}" + (f" ({self.detail})" if self.detail else "")


@dataclass(frozen=True)
class BatteryReport:
    """Rule ids, line numbers and counts only (and t-statistics of synthetic worlds)."""

    checks: tuple[CheckResult, ...]

    @property
    def passed(self) -> bool:
        """True when no check failed. A skipped check does not count against the case."""
        return all(check.status != "FAIL" for check in self.checks)

    def lines(self) -> list[str]:
        return [check.line() for check in self.checks]


def default_cuts(panel: pd.DataFrame, every_calendar_month: bool = False) -> list[int]:
    """Up to a dozen months spread over the panel, ending at the month before the last.

    every_calendar_month: move each cut to the nearest month with a calendar
    month of its own. Accounting values mostly change once a year, so a
    look-ahead of one month shows only at a cut in the month before a change.
    """
    months = sorted(int(month) for month in panel["yyyymm"].unique())[:-1]
    if not months:
        raise ValueError("the panel needs at least two months")
    if every_calendar_month:
        return _one_cut_per_calendar_month(month_range(months[0], int(panel["yyyymm"].max()))[:-1])
    return _spread(months)


def _spread(months: list[int]) -> list[int]:
    first = len(months) // N_CUTS
    positions = np.linspace(first, len(months) - 1, min(N_CUTS, len(months))).round().astype(int)
    return [months[position] for position in positions]


def _one_cut_per_calendar_month(months: list[int]) -> list[int]:
    """May goes to the last cut: most annual values change in June, and by then every signal has its history."""
    if len(months) < N_CUTS:
        raise ValueError("cuts in every calendar month need a panel of at least 13 months")
    places = {month: place for place, month in enumerate(months)}
    cuts = []
    for steps_back, cut in enumerate(reversed(_spread(months))):
        wanted = (MAY - 5 * steps_back - 1) % 12 + 1  # steps of five months go through all twelve
        cuts.append(min((month for month in months if month % 100 == wanted), key=lambda month: abs(places[month] - places[cut])))
    return sorted(cuts)


def check_result(name: str, check, describe) -> CheckResult:
    """Run one check. A crash is a failure; its message is withheld because it could quote data."""
    try:
        report = check()
    except Exception as error:
        return CheckResult(name, "FAIL", f"stopped by {type(error).__name__}")
    return CheckResult(name, "pass" if report.passed else "FAIL", describe(report))


def run_battery(
    case_dir, panel: pd.DataFrame, cut_months=None, null_world: bool = True, accounts: AccountsSource | None = None
) -> BatteryReport:
    """accounts: prepared for this panel, for a case that declares accounts. The null world makes its own."""
    spec = load_spec(Path(case_dir) / "spec.yaml")
    own = panel_accounts(spec, accounts, panel)
    cuts = default_cuts(panel, every_calendar_month=own is not None) if cut_months is None else list(cut_months)
    checks = [
        check_result(
            "lint",
            lambda: lint_case(case_dir),
            lambda r: ", ".join(f"{f.rule} at line {f.line}" for f in r.findings) or "no findings",
        ),
        check_result(
            "truncation",
            lambda: check_truncation(load_signal_function(case_dir), panel, cuts, spec=spec, accounts=accounts),
            lambda r: f"{r.cuts_failed} of {r.cuts_checked} cuts failed, {r.cells_changed} cells changed",
        ),
        check_result(
            "poison",
            lambda: check_poison(case_dir, panel, cuts, accounts),
            lambda r: f"{r.failures} of {r.cuts_checked * r.columns_checked} cut and column pairs failed, "
            f"{r.cells_changed} cells changed, {r.rows_compared} rows compared",
        ),
        check_result(
            "each stock on its own",
            lambda: check_separate(load_signal_function(case_dir), panel, accounts=own),
            lambda r: f"{r.runs_failed} of {r.runs} runs failed, {r.cells_changed} cells changed"
            + ("" if r.passed else f"; {OTHER_STOCKS}"),
        ),
    ]
    if null_world:
        checks.append(
            check_result(
                "null world",
                lambda: check_null_world(case_dir),
                lambda r: f"mean t {r.mean_t:.2f} over {r.seeds} seeds, bound {r.bound:.2f}",
            )
        )
    else:
        checks.append(CheckResult("null world", "skipped"))
    return BatteryReport(tuple(checks))
