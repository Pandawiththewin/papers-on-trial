"""Company accounts on the months and stocks of a monthly panel.

prepare_accounts runs once for a data file. case_accounts then gives one case
the items its spec declares, each under the spec's timing rule. When a value
becomes usable is decided in pot.fundamentals.timing and nowhere else.
"""

from dataclasses import dataclass, replace

import pandas as pd

from pot.data.months import month_range
from pot.fundamentals.contract import validate_annual, validate_quarterly
from pot.fundamentals.filters import standard_annual, standard_quarterly
from pot.fundamentals.link import Link, build_link, company_periods
from pot.fundamentals.rules import FundamentalsRules
from pot.fundamentals.timing import Aligned, by_announcement, fixed_lag, june_rule
from pot.trial.spec import CaseSpec


@dataclass(frozen=True)
class AccountsSource:
    """Everything the cases share: the tables after the standard filters, the link and the rules."""

    annual: pd.DataFrame
    quarterly: pd.DataFrame | None
    link: Link
    rules: FundamentalsRules


def earlier_value(values: pd.DataFrame, companies: pd.DataFrame, months_ago: int) -> pd.DataFrame:
    """The value of months_ago months before, blank unless the stock had the same company then as it has now.

    values and companies: wide tables with the same unbroken months and the
    same stocks. The first months_ago months are always blank.
    """
    before = companies.shift(months_ago)
    return values.shift(months_ago).where(before.notna() & (companies == before))


@dataclass(frozen=True)
class CaseAccounts:
    """One case's accounts, for the engine. Paper code sees only what PanelView.accounts returns."""

    items: dict[str, Aligned]
    companies: pd.DataFrame  # the company of every stock in every month, missing where there is none

    def value(self, item: str, months_ago: int = 0) -> pd.DataFrame:
        """The value usable in each month, or months_ago months before it. Always a new table."""
        if item not in self.items:
            raise KeyError(item)
        if type(months_ago) is not int or months_ago < 0:
            raise ValueError("months_ago must be a whole number of at least 0")
        values = self.items[item].values
        return earlier_value(values, self.companies, months_ago) if months_ago else values.copy()

    def moved(self, names: dict[int, int]) -> "CaseAccounts":
        """Only the stocks in names, each under its new number, as pot.battery.separate moves histories."""

        def move(table: pd.DataFrame) -> pd.DataFrame:
            return table[list(names)].rename(columns=names).sort_index(axis=1)

        items = {item: Aligned(move(aligned.values), move(aligned.periods)) for item, aligned in self.items.items()}
        return CaseAccounts(items, move(self.companies))


def _axes(panel: pd.DataFrame) -> tuple[list[int], list[int]]:
    """The months and stocks of a PanelView of this panel."""
    months = month_range(int(panel["yyyymm"].min()), int(panel["yyyymm"].max()))
    return months, sorted(int(permno) for permno in panel["permno"].unique())


def prepare_accounts(
    annual: pd.DataFrame,
    quarterly: pd.DataFrame | None,
    history: pd.DataFrame,
    panel: pd.DataFrame,
    rules: FundamentalsRules,
    tiers: tuple[int, ...],
) -> AccountsSource:
    """Filter the raw tables and link the panel's stocks. build_link applies the filter for the history."""
    annual = standard_annual(annual)
    quarterly = None if quarterly is None else standard_quarterly(quarterly)
    link = build_link(history, company_periods(annual, quarterly), *_axes(panel), rules, tiers=tiers)
    return AccountsSource(annual, quarterly, link, rules)


def _link_for(link: Link, months, permnos) -> Link:
    """The link on some of its months and stocks. Links after the last month are left out."""
    months, permnos = [int(month) for month in months], [int(permno) for permno in permnos]
    unknown = len(set(months) - set(link.months)), len(set(permnos) - set(link.permnos))
    if any(unknown):
        raise ValueError(f"the accounts were not prepared for {unknown[0]} of the months and {unknown[1]} of the stocks")
    table = link.table[link.table["permno"].isin(permnos) & (link.table["yyyymm"] <= months[-1])]
    return replace(link, table=table, months=months, permnos=permnos)


def case_accounts(spec: CaseSpec, source: AccountsSource, months, permnos) -> CaseAccounts:
    """The items the spec declares, on exactly these months and stocks (those of the case's view)."""
    declared, rules = spec.accounts, source.rules
    link = _link_for(source.link, months, permnos)
    items = {}
    if declared.annual:
        validate_annual(source.annual, declared.annual)
        for item in declared.annual:
            june = declared.timing == "june"
            items[item] = june_rule(source.annual, link, item) if june else fixed_lag(source.annual, link, item, rules)
    if declared.quarterly:
        if source.quarterly is None:
            raise ValueError("this case needs quarterly accounts, and the source has none")
        validate_quarterly(source.quarterly, declared.quarterly)
        for item in declared.quarterly:
            items[item] = by_announcement(source.quarterly, link, item, rules)
    return CaseAccounts(items, link.wide())


def panel_accounts(spec: CaseSpec, source: AccountsSource | None, panel: pd.DataFrame) -> CaseAccounts | None:
    """The case's accounts for a view of this panel; None for a case that declares no accounts."""
    if spec.accounts is None:
        return None
    if source is None:
        raise ValueError("this case declares accounts, and none were given")
    return case_accounts(spec, source, *_axes(panel))
