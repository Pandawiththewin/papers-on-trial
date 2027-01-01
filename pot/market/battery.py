"""Look-ahead checks for whole-market cases. Reports hold counts only (and t-statistics of made-up markets)."""

import ast
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from pot.battery.lint import Finding, LintReport, lint_source
from pot.battery.run import BatteryReport, CheckResult, check_result
from pot.market import api
from pot.market.data import MarketData, case_view, cut_after, poison_after
from pot.market.rules import load_market_rules
from pot.market.engine import return_names
from pot.market.runner import case_weights, load_weights_function, run_market_case
from pot.market.spec import MarketSpec, load_market_spec
from pot.stats.se import series_stats
from pot.synth.market import add_premium, make_market, to_monthly

# There are no stocks here: working across columns is, say, an average over predictors.
STOCK_ONLY_RULES = {"other-stocks", "stock-number"}


@dataclass(frozen=True)
class ChangeReport:
    cuts_checked: int
    cuts_failed: int  # for the poison check: pairs of a cut and an input
    weights_compared: int
    weights_changed: int

    @property
    def passed(self) -> bool:
        """Comparing no weights at all proves nothing, so it is not a pass."""
        return self.cuts_failed == 0 and self.weights_compared > 0


@dataclass(frozen=True)
class NullMarketReport:
    seeds: int
    mean_t: float  # nothing to find, and no premium
    mean_t_with_premium: float  # nothing to find but the premium for being invested
    standard_errors: float

    @property
    def bound(self) -> float:
        return self.standard_errors / math.sqrt(self.seeds)

    @property
    def passed(self) -> bool:
        """Both runs must pass. A nan, which means that some market gave no t-statistic, does not."""
        return abs(self.mean_t) <= self.bound and abs(self.mean_t_with_premium) <= self.bound


def default_cuts(calendar: pd.DatetimeIndex, n_cuts: int) -> list[pd.Timestamp]:
    """Dates spread over the calendar, ending at the date before the last."""
    usable = len(calendar) - 1
    if usable < 1:
        raise ValueError("the calendar needs at least two dates")
    n = min(n_cuts, usable)
    return [calendar[i] for i in np.linspace(usable // n_cuts, usable - 1, n).round().astype(int)]


def _count_changed(expected, actual, tolerance: float) -> tuple[int, int]:
    """How many numbers were compared (empty on both sides does not count) and how many differ."""
    a, b = np.asarray(expected, dtype=float), np.asarray(actual, dtype=float)
    both_empty = np.isnan(a) & np.isnan(b)
    return int((~both_empty).sum()), int((~(both_empty | (np.abs(a - b) <= tolerance))).sum())


def _check_changes(case_dir, data: MarketData, cuts, variants) -> ChangeReport:
    """Recompute the weights on every variant of the data and compare them up to the cut.

    The cut is made after the engine's lags, so the view on a date holds what was known then.
    """
    rules = load_market_rules()
    cuts = default_cuts(data.calendar, rules.n_cuts) if cuts is None else [pd.Timestamp(cut) for cut in cuts]
    if not cuts:
        raise ValueError("no cut dates given")
    if max(cuts) >= data.calendar[-1]:
        raise ValueError("every cut date must be before the last date")
    compute = load_weights_function(case_dir)
    spec = load_market_spec(Path(case_dir) / "spec.yaml")
    view = case_view(spec, data)
    full = case_weights(spec, compute, view)
    checked = failed = compared = changed = 0
    for cut in cuts:
        upto = view.calendar <= cut
        for variant in variants(view, cut):
            n, differing = _count_changed(full[upto], case_weights(spec, compute, variant)[upto], rules.comparison_tolerance)
            checked += 1
            failed += differing > 0
            compared += n
            changed += differing
    return ChangeReport(checked, failed, compared, changed)


def check_truncation(case_dir, data: MarketData, cuts=None) -> ChangeReport:
    """No weight up to a cut may change when everything not yet known at the cut is removed."""
    return _check_changes(case_dir, data, cuts, lambda view, cut: [cut_after(view, cut)])


def check_poison(case_dir, data: MarketData, cuts=None) -> ChangeReport:
    """No weight up to a cut may change when one input at a time turns to garbage after it."""
    return _check_changes(
        case_dir,
        data,
        cuts,
        lambda view, cut: [poison_after(view, cut, name) for name in view.series_names + view.event_names],
    )


def check_frozen(case_dir, data: MarketData) -> ChangeReport:
    """The own years' returns, average weights and beta may not change when all later data is removed.

    This tests the engine as well as the case: the checks above see the weights only.
    """
    spec = load_market_spec(Path(case_dir) / "spec.yaml")
    own_end = data.calendar[data.calendar.year <= spec.sample_end_year]
    if len(own_end) in (0, len(data.calendar)):
        raise ValueError("the data must have dates in and after the paper's own years")

    def numbers(run):
        returns = [run.held.loc[: own_end[-1]].to_numpy().ravel(), run.periods.loc[: own_end[-1], "judged"].to_numpy()]
        return np.concatenate([*returns, list(run.w_bar.values()), [run.beta]])

    full = numbers(run_market_case(case_dir, data))
    part = numbers(run_market_case(case_dir, cut_after(data, own_end[-1])))
    if len(full) != len(part):
        return ChangeReport(1, 1, len(full), abs(len(full) - len(part)))
    compared, changed = _count_changed(full, part, load_market_rules().comparison_tolerance)
    return ChangeReport(1, int(changed > 0), compared, changed)


def null_premiums(spec: MarketSpec, daily: float) -> dict[str, float]:
    """What each return series earns a day in a made-up market where nobody has any skill.

    The benchmark earns the premium, and each of its parts earns exactly what
    its slope on the benchmark explains. Equal premiums would not do: a plain
    fixed mix other than the benchmark's would then earn alpha without any
    skill. A traded series outside the benchmark earns the full premium, so a
    strategy that is simply invested in it is not excused.
    """
    weights = dict(spec.benchmark)
    size = sum(weight**2 for weight in weights.values())  # the made-up series are unrelated and equally volatile
    return {name: daily * weights[name] / size if name in weights else daily for name in return_names(spec)}


def check_null_market(case_dir, seeds=None) -> NullMarketReport:
    """Average the judged series' plain t-statistic over made-up markets with nothing to find.

    Every seed runs twice: with no premium at all, and with the premium of
    null_premiums. The second run stops a strategy that is paid for being
    invested rather than for its decisions, such as a usually-long rule
    judged on "excess".

    The markets cover the paper's own years. Every declared input that is
    neither traded nor in the benchmark is a slow-moving series of its own,
    unrelated to the returns.
    """
    rules = load_market_rules()
    spec = load_market_spec(Path(case_dir) / "spec.yaml")
    seeds = list(range(1, rules.null_seeds + 1) if seeds is None else seeds)
    if not seeds:
        raise ValueError("no seeds given")
    premiums = {"mkt": 0.0, **null_premiums(spec, rules.null_daily_premium)}
    returns = tuple(name for name in premiums if name != "mkt")
    t_values = []
    for seed in seeds:
        quiet = make_market(
            seed,
            spec.sample_start_year - rules.null_years_before_sample,
            spec.publication_year + rules.null_years_after_publication,
            predictors=tuple(need.name for need in spec.series if need.name not in (*premiums, "rf")),
            events=spec.events,
            returns=returns,
        )
        row = []
        for market in (quiet, add_premium(quiet, premiums)):
            market = market if spec.calendar == "daily" else to_monthly(market, tuple(premiums))
            monthly = run_market_case(case_dir, market).monthly["ret_ls"]
            row.append(series_stats(monthly, lags=0).t_plain)  # lags only affect the robust t
        t_values.append(row)
    without, with_premium = np.mean(t_values, axis=0)
    return NullMarketReport(len(seeds), float(without), float(with_premium), rules.null_bound_standard_errors)


def _import_ok(node) -> bool:
    """The helpers of pot.market.api by name, no other part of pot, and otherwise what the stock lint allows."""
    modules = [alias.name for alias in node.names] if isinstance(node, ast.Import) else [node.module or ""]
    if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module == api.__name__:
        return all(alias.name in api.__all__ for alias in node.names)
    if any(module.split(".")[0] == "pot" for module in modules):
        return False
    return lint_source(ast.unparse(node)).passed


def lint_market_source(source: str) -> LintReport:
    """The stock lint, with pot.market.api in place of pot.api and without the rules about other stocks."""
    report = lint_source(source)
    if any(finding.rule == "syntax" for finding in report.findings):
        return report
    imports = [node for node in ast.walk(ast.parse(source)) if isinstance(node, (ast.Import, ast.ImportFrom))]
    found = {finding for finding in report.findings if finding.rule not in STOCK_ONLY_RULES | {"import"}}
    found |= {Finding(line=node.lineno, rule="import") for node in imports if not _import_ok(node)}
    return LintReport(tuple(sorted(found)))


def run_market_battery(case_dir, data: MarketData, cuts=None, null_market: bool = True) -> BatteryReport:
    def changes(report: ChangeReport) -> str:
        return (
            f"{report.cuts_failed} of {report.cuts_checked} comparisons failed, "
            f"{report.weights_changed} of {report.weights_compared} numbers changed"
        )

    checks = [
        check_result(
            "lint",
            lambda: lint_market_source((Path(case_dir) / "signal.py").read_text(encoding="utf-8")),
            lambda r: ", ".join(f"{f.rule} at line {f.line}" for f in r.findings) or "no findings",
        ),
        check_result("truncation", lambda: check_truncation(case_dir, data, cuts), changes),
        check_result("poison", lambda: check_poison(case_dir, data, cuts), changes),
        check_result("frozen", lambda: check_frozen(case_dir, data), changes),
    ]
    if null_market:
        checks.append(
            check_result(
                "null market",
                lambda: check_null_market(case_dir),
                lambda r: f"mean t {r.mean_t:.2f} without and {r.mean_t_with_premium:.2f} with a premium, "
                f"over {r.seeds} seeds, bound {r.bound:.2f}",
            )
        )
    else:
        checks.append(CheckResult("null market", "skipped"))
    return BatteryReport(tuple(checks))
