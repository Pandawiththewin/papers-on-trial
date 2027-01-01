"""Load and check the spec.yaml of a whole-market case."""

import math
from dataclasses import dataclass
from pathlib import Path

import yaml

from pot.trial.spec import SpecError, _need, _one_of

MARKET = "mkt"
CALENDARS = ("daily", "monthly")
JUDGED = ("excess", "timing", "alpha")
FIELDS = {
    "paper_id", "title", "kind", "calendar", "series", "events", "judged", "sample", "publication_year", "sign",
    "rules", "ambiguities", "traded", "benchmark",
}  # fmt: skip


@dataclass(frozen=True)
class SeriesNeed:
    """One input. lag is how many periods after its date a value becomes known; the engine applies it."""

    name: str
    lag: int


@dataclass(frozen=True)
class MarketSpec:
    paper_id: str
    title: str
    calendar: str
    series: tuple[SeriesNeed, ...]
    events: tuple[str, ...]
    judged: str
    sample_start_year: int
    sample_end_year: int
    publication_year: int
    sign: int
    rules: tuple
    ambiguities: tuple
    traded: tuple[str, ...] = (MARKET,)  # the return series the weights are for
    benchmark: tuple[tuple[str, float], ...] = ((MARKET, 1.0),)  # fixed weights, restored every period


def _only(mapping: dict, allowed: set, where: str) -> None:
    unknown = sorted(str(key) for key in set(mapping) - allowed)
    if unknown:
        raise SpecError(f"unknown settings in {where}: {unknown}")


def _series_need(row) -> SeriesNeed:
    name, lag = str(_need(row, "name", "a series")), _need(row, "lag", "a series")
    _only(row, {"name", "lag"}, "a series")
    if type(lag) is not int or lag < 0:
        raise SpecError(f"lag of {name} must be a whole number of periods, zero or more")
    return SeriesNeed(name, lag)


def _list_of(raw, name: str) -> list:
    if not isinstance(raw, list):
        raise SpecError(f"{name} must be a list")
    return raw


def _traded(raw) -> tuple[str, ...]:
    names = [raw] if isinstance(raw, str) else _list_of(raw, "traded")
    if not names:
        raise SpecError("traded must name at least one series")
    if len(names) != len(set(names)):
        raise SpecError("a traded series is named twice")
    return tuple(str(name) for name in names)


def _benchmark(raw) -> tuple[tuple[str, float], ...]:
    if isinstance(raw, str):
        return ((raw, 1.0),)
    if not isinstance(raw, dict) or not raw:
        raise SpecError("benchmark must be one series, or fixed weights by series")
    for weight in raw.values():
        if type(weight) not in (int, float) or not 0 < weight < math.inf:
            raise SpecError("benchmark weights must be positive numbers")
    return tuple((str(name), float(weight)) for name, weight in raw.items())


def _check_return_series(names, series: tuple[SeriesNeed, ...]) -> None:
    lags = {need.name: need.lag for need in series}
    for name in names:
        if name not in lags:
            raise SpecError(f"series must include {name}, which is traded or in the benchmark")
        if lags[name] != 0:
            raise SpecError(f"{name} is a return, known the same day, so its lag must be 0")


def load_market_spec(path) -> MarketSpec:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    sample = _need(raw, "sample", "spec")
    _only(raw, FIELDS, "spec")
    rules = _list_of(_need(raw, "rules", "spec"), "rules")
    if not rules:
        raise SpecError("rules must not be empty")
    for rule in rules:
        for key in ("id", "text", "source", "basis"):
            _need(rule, key, "a rule")
        _one_of(rule["basis"], ("stated", "translation"), "rule basis")
    series = tuple(_series_need(row) for row in _list_of(_need(raw, "series", "spec"), "series"))
    events = tuple(str(name) for name in _list_of(raw.get("events") or [], "events"))
    names = [need.name for need in series] + list(events)
    if len(names) != len(set(names)):
        raise SpecError("a series or event list is named twice")
    traded = _traded(raw.get("traded", MARKET))
    benchmark = _benchmark(raw.get("benchmark", MARKET))
    _check_return_series([*traded, *(name for name, _ in benchmark)], series)
    _one_of(_need(raw, "kind", "spec"), ("market",), "kind")
    spec = MarketSpec(
        paper_id=str(_need(raw, "paper_id", "spec")),
        title=str(_need(raw, "title", "spec")),
        calendar=_one_of(_need(raw, "calendar", "spec"), CALENDARS, "calendar"),
        series=series,
        events=events,
        judged=_one_of(_need(raw, "judged", "spec"), JUDGED, "judged"),
        sample_start_year=int(_need(sample, "start_year", "sample")),
        sample_end_year=int(_need(sample, "end_year", "sample")),
        publication_year=int(_need(raw, "publication_year", "spec")),
        sign=_one_of(_need(raw, "sign", "spec"), (1, -1), "sign"),
        rules=tuple(rules),
        ambiguities=tuple(raw.get("ambiguities") or ()),
        traded=traded,
        benchmark=benchmark,
    )
    _only(sample, {"start_year", "end_year"}, "sample")
    if not spec.sample_start_year <= spec.sample_end_year <= spec.publication_year:
        raise SpecError("need sample start_year <= end_year <= publication_year")
    return spec
