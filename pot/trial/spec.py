"""Load and check a case's spec.yaml."""

import math
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from pot.data.universe import BASES, EXCHANGES
from pot.fundamentals.contract import ANNUAL_COLUMNS, QUARTERLY_COLUMNS
from pot.portfolio.longshort import EVERY_MONTH

MAX_HOLDING_MONTHS = 60
CUTS = ("at_least", "at_most")


class SpecError(ValueError):
    """The spec file is incomplete or inconsistent."""


@dataclass(frozen=True)
class AccountsSpec:
    """The accounting items a case uses. Quarterly items always count from the month of their announcement."""

    timing: str | None  # of the annual items: june or fixed_lag; None without annual items
    annual: tuple[str, ...]
    quarterly: tuple[str, ...]


@dataclass(frozen=True)
class CaseSpec:
    paper_id: str
    title: str
    kind: str
    sample_start_year: int
    sample_end_year: int
    publication_year: int
    signal_name: str
    sign: int
    universe: str
    n_quantiles: int | None  # None with sort thresholds
    weighting: str
    breakpoints: str | None  # None with sort thresholds
    rules: tuple
    ambiguities: tuple
    accounts: AccountsSpec | None = None
    exchanges: tuple[str, ...] = EXCHANGES
    exclude_financials: bool = False
    min_price: float | None = None
    formation_months: tuple[int, ...] = EVERY_MONTH  # calendar months at whose end portfolios are formed
    holding_months: int = 1
    sort: str = "quantiles"  # or "thresholds"
    long_cut: tuple[str, float] | None = None  # with thresholds: ("at_least" or "at_most", value)
    short_cut: tuple[str, float] | None = None


def need(mapping: dict, key: str, where: str):
    if not isinstance(mapping, dict) or key not in mapping:
        raise SpecError(f"missing '{key}' in {where}")
    return mapping[key]


def one_of(value, allowed: tuple, name: str):
    if value not in allowed:
        raise SpecError(f"{name} must be one of {list(allowed)}")
    return value


def _only(mapping: dict, allowed: tuple, where: str) -> None:
    unknown = sorted(str(key) for key in set(mapping) - set(allowed))
    if unknown:
        raise SpecError(f"unknown keys in {where}: {unknown}")


def _items(part: dict, where: str) -> tuple[str, ...]:
    items = need(part, "items", where)
    if not isinstance(items, list) or not items:
        raise SpecError(f"{where} needs a list of at least one item")
    for item in items:
        if not isinstance(item, str) or not re.fullmatch("[a-z][a-z0-9_]*", item):
            raise SpecError(f"item names in {where} must be lower-case words")
        if item in {**ANNUAL_COLUMNS, **QUARTERLY_COLUMNS}:
            raise SpecError(f"not an accounting value, so {where} cannot use it: {item}")
    return tuple(items)


def _accounts(raw: dict) -> AccountsSpec | None:
    if "accounts" not in raw:
        return None
    section = raw["accounts"]
    if not isinstance(section, dict) or not section:
        raise SpecError("accounts must declare annual or quarterly items, or both")
    _only(section, ("annual", "quarterly"), "accounts")
    timing, annual, quarterly = None, (), ()
    if "annual" in section:
        timing = one_of(need(section["annual"], "timing", "accounts.annual"), ("june", "fixed_lag"), "accounts.annual timing")
        _only(section["annual"], ("timing", "items"), "accounts.annual")
        annual = _items(section["annual"], "accounts.annual")
    if "quarterly" in section:
        quarterly = _items(section["quarterly"], "accounts.quarterly")
        _only(section["quarterly"], ("items",), "accounts.quarterly")
    both = annual + quarterly
    repeated = sorted({item for item in both if both.count(item) > 1})
    if repeated:
        raise SpecError(f"items declared twice in accounts: {repeated}")
    return AccountsSpec(timing, annual, quarterly)


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _whole_between(value, low: int, high: int) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and low <= value <= high


def _universe(section) -> dict:
    """The fields of CaseSpec that describe the universe: one word, or a mapping with options."""
    if not isinstance(section, dict):
        return {"universe": one_of(section, tuple(BASES), "universe")}
    _only(section, ("base", "exchanges", "exclude_financials", "min_price"), "universe")
    fields = {"universe": one_of(need(section, "base", "universe"), tuple(BASES), "universe base")}
    if "exchanges" in section:
        chosen = section["exchanges"]
        if not isinstance(chosen, list) or not chosen or any(chosen.count(x) > 1 or x not in EXCHANGES for x in chosen):
            raise SpecError(f"universe exchanges must be a list of different names out of {list(EXCHANGES)}")
        fields["exchanges"] = tuple(chosen)
    if "exclude_financials" in section:
        if not isinstance(section["exclude_financials"], bool):
            raise SpecError("universe exclude_financials must be true or false")
        fields["exclude_financials"] = section["exclude_financials"]
    if "min_price" in section:
        if not _is_number(section["min_price"]) or section["min_price"] <= 0:
            raise SpecError("universe min_price must be a number above zero")
        fields["min_price"] = float(section["min_price"])
    return fields


def _holding(portfolio: dict) -> dict:
    """The fields of CaseSpec that say when portfolios are formed and how long they are held."""
    if "rebalance" in portfolio:
        one_of(portfolio["rebalance"], ("monthly",), "rebalance")
        if "formation_months" in portfolio or "holding_months" in portfolio:
            raise SpecError("rebalance cannot be combined with formation_months or holding_months")
    months = portfolio.get("formation_months", "all")
    if months == "all":
        months = list(EVERY_MONTH)
    if not isinstance(months, list) or not months or not all(_whole_between(month, 1, 12) for month in months):
        raise SpecError("formation_months must be all or a list of calendar months from 1 to 12")
    if len(set(months)) != len(months):
        raise SpecError("formation_months names a month twice")
    holding = portfolio.get("holding_months", 1)
    if not _whole_between(holding, 1, MAX_HOLDING_MONTHS):
        raise SpecError(f"holding_months must be a whole number from 1 to {MAX_HOLDING_MONTHS}")
    ordered = sorted(months)
    apart = max((later - earlier) % 12 or 12 for earlier, later in zip(ordered, ordered[1:] + ordered[:1]))
    if holding < apart:  # the release gate refuses a record with gaps: say so when the spec is written
        raise SpecError(f"holding_months {holding} leaves months without a portfolio: formation months are {apart} months apart")
    return {"formation_months": tuple(ordered), "holding_months": holding}


def _cut(portfolio: dict, side: str) -> tuple[str, float]:
    section = need(portfolio, side, "portfolio")
    if not isinstance(section, dict) or len(section) != 1 or not set(section) <= set(CUTS):
        raise SpecError(f"portfolio.{side} needs exactly one of {list(CUTS)}")
    ((cut, value),) = section.items()
    if not _is_number(value):
        raise SpecError(f"portfolio.{side} {cut} must be a number")
    return cut, float(value)


def _sort(portfolio: dict, sign: int) -> dict:
    """The fields of CaseSpec that say which stocks are bought and sold."""
    everywhere = ("sort", "weighting", "rebalance", "formation_months", "holding_months")
    sort = one_of(portfolio.get("sort", "quantiles"), ("quantiles", "thresholds"), "sort")
    if sort == "quantiles":
        _only(portfolio, (*everywhere, "n_quantiles", "breakpoints"), "portfolio")
        n_quantiles = int(need(portfolio, "n_quantiles", "portfolio"))
        if n_quantiles < 2:
            raise SpecError("n_quantiles must be at least 2")
        breakpoints = one_of(need(portfolio, "breakpoints", "portfolio"), ("all", "nyse"), "breakpoints")
        return {"sort": sort, "n_quantiles": n_quantiles, "breakpoints": breakpoints}
    _only(portfolio, (*everywhere, "long", "short"), "portfolio")
    if sign != 1:
        raise SpecError("sign must be 1 when the sort is by thresholds: the two sides say which values are bought")
    long, short = _cut(portfolio, "long"), _cut(portfolio, "short")
    values = {long[0]: long[1], short[0]: short[1]}
    if len(values) < 2 or values["at_most"] >= values["at_least"]:
        raise SpecError("the long and the short thresholds overlap")
    return {"sort": sort, "n_quantiles": None, "breakpoints": None, "long_cut": long, "short_cut": short}


def load_spec(path) -> CaseSpec:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    sample = need(raw, "sample", "spec")
    signal = need(raw, "signal", "spec")
    portfolio = need(raw, "portfolio", "spec")
    rules = need(raw, "rules", "spec")
    if not rules:
        raise SpecError("rules must not be empty")
    for rule in rules:
        for key in ("id", "text", "source", "basis"):
            need(rule, key, "a rule")
        one_of(rule["basis"], ("stated", "translation"), "rule basis")
    sign = one_of(need(signal, "sign", "signal"), (1, -1), "sign")
    spec = CaseSpec(
        paper_id=str(need(raw, "paper_id", "spec")),
        title=str(need(raw, "title", "spec")),
        kind=one_of(need(raw, "kind", "spec"), ("stock",), "kind"),
        sample_start_year=int(need(sample, "start_year", "sample")),
        sample_end_year=int(need(sample, "end_year", "sample")),
        publication_year=int(need(raw, "publication_year", "spec")),
        signal_name=str(need(signal, "name", "signal")),
        sign=sign,
        weighting=one_of(need(portfolio, "weighting", "portfolio"), ("equal", "value"), "weighting"),
        rules=tuple(rules),
        ambiguities=tuple(raw.get("ambiguities") or ()),
        accounts=_accounts(raw),
        **_universe(need(raw, "universe", "spec")),
        **_holding(portfolio),
        **_sort(portfolio, sign),
    )
    if spec.breakpoints == "nyse" and "N" not in spec.exchanges:
        raise SpecError("breakpoints nyse need exchange N in the universe")
    if not spec.sample_start_year <= spec.sample_end_year <= spec.publication_year:
        raise SpecError("need sample start_year <= end_year <= publication_year")
    return spec
