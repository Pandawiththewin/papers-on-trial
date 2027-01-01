"""Run every look-ahead check on one case."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from pot.battery.lint import lint_case
from pot.battery.null_world import check_null_world
from pot.battery.poison import check_poison
from pot.battery.separate import check_separate
from pot.battery.truncation import check_truncation
from pot.trial.runner import load_signal_function

N_CUTS = 12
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


def default_cuts(panel: pd.DataFrame) -> list[int]:
    """Up to a dozen months spread over the panel, ending at the month before the last."""
    months = sorted(int(month) for month in panel["yyyymm"].unique())[:-1]
    if not months:
        raise ValueError("the panel needs at least two months")
    first = len(months) // N_CUTS
    positions = np.linspace(first, len(months) - 1, min(N_CUTS, len(months))).round().astype(int)
    return [months[position] for position in positions]


def check_result(name: str, check, describe) -> CheckResult:
    """Run one check. A crash is a failure; its message is withheld because it could quote data."""
    try:
        report = check()
    except Exception as error:
        return CheckResult(name, "FAIL", f"stopped by {type(error).__name__}")
    return CheckResult(name, "pass" if report.passed else "FAIL", describe(report))


def run_battery(case_dir, panel: pd.DataFrame, cut_months=None, null_world: bool = True) -> BatteryReport:
    cuts = default_cuts(panel) if cut_months is None else list(cut_months)
    checks = [
        check_result(
            "lint",
            lambda: lint_case(case_dir),
            lambda r: ", ".join(f"{f.rule} at line {f.line}" for f in r.findings) or "no findings",
        ),
        check_result(
            "truncation",
            lambda: check_truncation(load_signal_function(case_dir), panel, cuts),
            lambda r: f"{r.cuts_failed} of {r.cuts_checked} cuts failed, {r.cells_changed} cells changed",
        ),
        check_result(
            "poison",
            lambda: check_poison(case_dir, panel, cuts),
            lambda r: f"{r.failures} of {r.cuts_checked * r.columns_checked} cut and column pairs failed, "
            f"{r.cells_changed} cells changed, {r.rows_compared} rows compared",
        ),
        check_result(
            "each stock on its own",
            lambda: check_separate(load_signal_function(case_dir), panel),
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
