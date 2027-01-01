"""The comparison that decides whether accounting papers are trusted (design spec, section 9).

Our own asset-growth signal, built with the identifier link, against the
public one, which was built with the commercial link table. The floors and
the order in which link tiers are tried are in the rules file. Neither may be
tuned on results: nothing here takes a return or a portfolio.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from pot.fundamentals import leaving
from pot.fundamentals.link import Link, LinkDiagnostics, build_link, company_periods, link_diagnostics
from pot.fundamentals.rules import FundamentalsRules
from pot.fundamentals.timing import fixed_lag

MONTH_COUNTS = ("reference_months", "common_months", "agreeing_months", "own_only_months")


@dataclass(frozen=True)
class ValidationReport:
    """Exact counts and shares, for use inside the locked area. Only for_release() may leave it."""

    reference_months: int  # stock-months the reference has, after the start year
    common_months: int
    agreeing_months: int
    own_only_months: int  # ours, in the same years, that the reference does not have
    reference_stocks: int
    common_stocks: int
    min_coverage: float
    min_agreement: float
    by_year: pd.DataFrame

    @property
    def coverage(self) -> float:
        """Share of the reference's stock-months that we also have."""
        return self.common_months / self.reference_months

    @property
    def agreement(self) -> float:
        """Share of the common stock-months that agree. Nothing in common counts as no agreement."""
        return self.agreeing_months / self.common_months if self.common_months else 0.0

    @property
    def coverage_ok(self) -> bool:
        return self.coverage >= self.min_coverage

    @property
    def agreement_ok(self) -> bool:
        return self.agreement >= self.min_agreement

    @property
    def passed(self) -> bool:
        return self.coverage_ok and self.agreement_ok

    def for_release(self) -> dict:
        """Bands and rounded shares. Years, and overall shares, on fewer than 20 stocks are left out."""
        enough = min(self.reference_stocks, self.common_stocks) >= leaving.SMALLEST
        stocks = ("reference_stocks", "common_stocks")
        return {
            **{name: getattr(self, name) for name in ("passed", "coverage_ok", "agreement_ok")},
            **{name: leaving.share(getattr(self, name)) if enough else None for name in ("coverage", "agreement")},
            **{name: leaving.band(getattr(self, name)) for name in (*stocks, *MONTH_COUNTS)},
            **leaving.years(self.by_year, list(stocks)),
        }


def asset_growth(annual: pd.DataFrame, link: Link, rules: FundamentalsRules) -> pd.DataFrame:
    """Total assets against total assets 12 months before, both by the fixed lag, as the public reference does it.

    Missing where the earlier value is not above zero, or belonged to another
    company. The first 12 months of the table are always missing.
    """
    now = fixed_lag(annual, link, "at", rules).values
    before = now.shift(12)
    linked = link.table[["permno", "yyyymm", "gvkey"]]
    owner = linked.assign(yyyymm=linked["yyyymm"] + 100)  # the same month a year later
    same = linked.merge(owner, on=["permno", "yyyymm", "gvkey"]).assign(same=1.0)
    same = same.pivot(index="yyyymm", columns="permno", values="same").reindex(index=now.index, columns=now.columns)
    return ((now - before) / before).where((before > 0) & same.notna())


def compare_with_reference(own: pd.DataFrame, reference: pd.DataFrame, rules: FundamentalsRules) -> ValidationReport:
    """Coverage and agreement in the years after validation_after_year.

    own: a wide table. reference: one row per stock-month, with the columns
    permno, yyyymm and reference.
    """
    missing = sorted({"permno", "yyyymm", "reference"} - set(reference.columns))
    if missing:
        raise ValueError(f"the reference has missing columns: {missing}")
    repeated = int(reference.duplicated(["permno", "yyyymm"]).sum())
    if repeated:
        raise ValueError(f"the reference has {repeated} repeated stock-months")
    ours = own.stack().rename("own").rename_axis(["yyyymm", "permno"]).reset_index()
    rows = pd.merge(reference[["permno", "yyyymm", "reference"]], ours, on=["permno", "yyyymm"], how="outer")
    rows = rows[rows["yyyymm"] // 100 > rules.validation_after_year]
    has_reference, has_own = np.isfinite(rows["reference"]), np.isfinite(rows["own"])
    if not has_reference.any():
        raise ValueError(f"there are no reference values after {rules.validation_after_year}")
    close = (rows["own"] - rows["reference"]).abs() <= rules.validation_tolerance * rows["reference"].abs()
    marks = pd.DataFrame(
        {
            "reference_months": has_reference,
            "common_months": has_reference & has_own,
            "agreeing_months": has_reference & has_own & close,
            "own_only_months": has_own & ~has_reference,
        }
    )
    year = (rows["yyyymm"] // 100).rename("year")
    by_year = marks.groupby(year).sum()
    totals = {name: int(total) for name, total in by_year.sum().items()}
    for name in ("reference", "common"):
        stocks = rows["permno"].where(marks[f"{name}_months"])
        totals[f"{name}_stocks"] = stocks.nunique()
        by_year[f"{name}_stocks"] = stocks.groupby(year).nunique()
    by_year["coverage"] = by_year["common_months"] / by_year["reference_months"]
    by_year["agreement"] = by_year["agreeing_months"] / by_year["common_months"]
    return ValidationReport(
        **totals, min_coverage=rules.validation_min_coverage, min_agreement=rules.validation_min_agreement, by_year=by_year
    )


@dataclass(frozen=True)
class LinkChoice:
    """tiers and link are None when no setting met both floors: accounting papers are then not rebuilt here."""

    tiers: tuple[int, ...] | None
    link: Link | None
    reports: dict[tuple[int, ...], ValidationReport]  # one for each setting tried, in order
    diagnostics: dict[tuple[int, ...], LinkDiagnostics]

    @property
    def passed(self) -> bool:
        return self.tiers is not None


def choose_link(
    history: pd.DataFrame,
    annual: pd.DataFrame,
    reference: pd.DataFrame,
    months,
    permnos,
    rules: FundamentalsRules,
    quarterly: pd.DataFrame | None = None,
) -> LinkChoice:
    """Try the tiers in the order of the rules file and stop at the first setting that meets both floors.

    annual and quarterly: tables after the standard filters. Only coverage
    and agreement with the reference signal decide.
    """
    periods = company_periods(annual, quarterly)
    reports, diagnostics = {}, {}
    for number in range(1, len(rules.link_tiers) + 1):
        tiers = rules.link_tiers[:number]
        link = build_link(history, periods, months, permnos, rules, tiers=tiers)
        diagnostics[tiers] = link_diagnostics(link)
        reports[tiers] = compare_with_reference(asset_growth(annual, link, rules), reference, rules)
        if reports[tiers].passed:
            return LinkChoice(tiers, link, reports, diagnostics)
    return LinkChoice(None, None, reports, diagnostics)
