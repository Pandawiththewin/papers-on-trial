"""The accounts as they were known at the end of a month, for the look-ahead checks.

When a record became known is worked out in pot.fundamentals.usable, apart
from the engine's own timing, so a mistake in that timing shows here too. The
link is held fixed: it is built with hindsight (see pot.fundamentals.link).
"""

from dataclasses import replace

import pandas as pd

from pot.data.accounts import AccountsSource
from pot.fundamentals.usable import usable_months
from pot.trial.spec import CaseSpec


def _not_known(table: pd.DataFrame, rule: str, source: AccountsSource, cut: int) -> pd.Series:
    """True for the records that the rule does not yet make usable at the end of the cut month."""
    return usable_months(table, rule, source.rules)["known"] > 12 * (cut // 100) + cut % 100


def known_by(source: AccountsSource, spec: CaseSpec, cut: int) -> AccountsSource:
    """Only the records the case could use by the end of the cut month."""
    kept = {}
    if spec.accounts.annual:
        kept["annual"] = source.annual[~_not_known(source.annual, spec.accounts.timing, source, cut)]
    if spec.accounts.quarterly:
        kept["quarterly"] = source.quarterly[~_not_known(source.quarterly, "announcement", source, cut)]
    return replace(source, **kept)


def poisoned_after(source: AccountsSource, spec: CaseSpec, cut: int, item: str) -> AccountsSource:
    """All records, with one item turned to garbage where the case could not use it by the cut month.

    Missing values stay missing. The garbage reverses the order of the values,
    for the reason given in pot.battery.poison.poison_after.
    """
    name, rule = ("annual", spec.accounts.timing) if item in spec.accounts.annual else ("quarterly", "announcement")
    table = getattr(source, name)
    garbage = -10.0 * table[item] - 0.5
    return replace(source, **{name: table.assign(**{item: table[item].mask(_not_known(table, rule, source, cut), garbage)})})
