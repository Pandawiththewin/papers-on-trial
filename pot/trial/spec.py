"""Load and check a case's spec.yaml."""

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from pot.fundamentals.contract import ANNUAL_COLUMNS, QUARTERLY_COLUMNS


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
    n_quantiles: int
    weighting: str
    breakpoints: str
    rebalance: str
    rules: tuple
    ambiguities: tuple
    accounts: AccountsSpec | None = None


def _need(mapping: dict, key: str, where: str):
    if not isinstance(mapping, dict) or key not in mapping:
        raise SpecError(f"missing '{key}' in {where}")
    return mapping[key]


def _one_of(value, allowed: tuple, name: str):
    if value not in allowed:
        raise SpecError(f"{name} must be one of {list(allowed)}")
    return value


def _only(mapping: dict, allowed: tuple, where: str) -> None:
    unknown = sorted(str(key) for key in set(mapping) - set(allowed))
    if unknown:
        raise SpecError(f"unknown keys in {where}: {unknown}")


def _items(part: dict, where: str) -> tuple[str, ...]:
    items = _need(part, "items", where)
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
        timing = _one_of(_need(section["annual"], "timing", "accounts.annual"), ("june", "fixed_lag"), "accounts.annual timing")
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


def load_spec(path) -> CaseSpec:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    sample = _need(raw, "sample", "spec")
    signal = _need(raw, "signal", "spec")
    portfolio = _need(raw, "portfolio", "spec")
    rules = _need(raw, "rules", "spec")
    if not rules:
        raise SpecError("rules must not be empty")
    for rule in rules:
        for key in ("id", "text", "source", "basis"):
            _need(rule, key, "a rule")
        _one_of(rule["basis"], ("stated", "translation"), "rule basis")
    spec = CaseSpec(
        paper_id=str(_need(raw, "paper_id", "spec")),
        title=str(_need(raw, "title", "spec")),
        kind=_one_of(_need(raw, "kind", "spec"), ("stock",), "kind"),
        sample_start_year=int(_need(sample, "start_year", "sample")),
        sample_end_year=int(_need(sample, "end_year", "sample")),
        publication_year=int(_need(raw, "publication_year", "spec")),
        signal_name=str(_need(signal, "name", "signal")),
        sign=_one_of(_need(signal, "sign", "signal"), (1, -1), "sign"),
        universe=_one_of(_need(raw, "universe", "spec"), ("ff_common",), "universe"),
        n_quantiles=int(_need(portfolio, "n_quantiles", "portfolio")),
        weighting=_one_of(_need(portfolio, "weighting", "portfolio"), ("equal", "value"), "weighting"),
        breakpoints=_one_of(_need(portfolio, "breakpoints", "portfolio"), ("all", "nyse"), "breakpoints"),
        rebalance=_one_of(_need(portfolio, "rebalance", "portfolio"), ("monthly",), "rebalance"),
        rules=tuple(rules),
        ambiguities=tuple(raw.get("ambiguities") or ()),
        accounts=_accounts(raw),
    )
    if spec.n_quantiles < 2:
        raise SpecError("n_quantiles must be at least 2")
    if not spec.sample_start_year <= spec.sample_end_year <= spec.publication_year:
        raise SpecError("need sample start_year <= end_year <= publication_year")
    return spec
