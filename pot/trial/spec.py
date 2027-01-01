"""Load and check a case's spec.yaml."""

from dataclasses import dataclass
from pathlib import Path

import yaml


class SpecError(ValueError):
    """The spec file is incomplete or inconsistent."""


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


def need(mapping: dict, key: str, where: str):
    if not isinstance(mapping, dict) or key not in mapping:
        raise SpecError(f"missing '{key}' in {where}")
    return mapping[key]


def one_of(value, allowed: tuple, name: str):
    if value not in allowed:
        raise SpecError(f"{name} must be one of {list(allowed)}")
    return value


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
    spec = CaseSpec(
        paper_id=str(need(raw, "paper_id", "spec")),
        title=str(need(raw, "title", "spec")),
        kind=one_of(need(raw, "kind", "spec"), ("stock",), "kind"),
        sample_start_year=int(need(sample, "start_year", "sample")),
        sample_end_year=int(need(sample, "end_year", "sample")),
        publication_year=int(need(raw, "publication_year", "spec")),
        signal_name=str(need(signal, "name", "signal")),
        sign=one_of(need(signal, "sign", "signal"), (1, -1), "sign"),
        universe=one_of(need(raw, "universe", "spec"), ("ff_common",), "universe"),
        n_quantiles=int(need(portfolio, "n_quantiles", "portfolio")),
        weighting=one_of(need(portfolio, "weighting", "portfolio"), ("equal", "value"), "weighting"),
        breakpoints=one_of(need(portfolio, "breakpoints", "portfolio"), ("all", "nyse"), "breakpoints"),
        rebalance=one_of(need(portfolio, "rebalance", "portfolio"), ("monthly",), "rebalance"),
        rules=tuple(rules),
        ambiguities=tuple(raw.get("ambiguities") or ()),
    )
    if spec.n_quantiles < 2:
        raise SpecError("n_quantiles must be at least 2")
    if not spec.sample_start_year <= spec.sample_end_year <= spec.publication_year:
        raise SpecError("need sample start_year <= end_year <= publication_year")
    return spec
