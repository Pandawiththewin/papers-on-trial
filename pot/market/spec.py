"""Load and check the spec.yaml of a whole-market case."""

from dataclasses import dataclass
from pathlib import Path

import yaml

from pot.trial.spec import SpecError, _need, _one_of

MARKET = "mkt"
CALENDARS = ("daily", "monthly")
JUDGED = ("excess", "timing", "alpha")
FIELDS = {
    "paper_id", "title", "kind", "calendar", "series", "events", "judged", "sample", "publication_year", "sign",
    "rules", "ambiguities",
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


def _only(mapping: dict, allowed: set, where: str) -> None:
    unknown = sorted(str(key) for key in set(mapping) - allowed)
    if unknown:
        raise SpecError(f"unknown settings in {where}: {unknown}")


def _series_need(row) -> SeriesNeed:
    name, lag = str(_need(row, "name", "a series")), _need(row, "lag", "a series")
    _only(row, {"name", "lag"}, "a series")
    if type(lag) is not int or lag < 0:
        raise SpecError(f"lag of {name} must be a whole number of periods, zero or more")
    if name == MARKET and lag != 0:
        raise SpecError(f"{MARKET} is known the same day, so its lag must be 0")
    return SeriesNeed(name, lag)


def _list_of(raw, name: str) -> list:
    if not isinstance(raw, list):
        raise SpecError(f"{name} must be a list")
    return raw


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
    if MARKET not in names[: len(series)]:
        raise SpecError(f"series must include {MARKET}, the market's excess return")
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
    )
    _only(sample, {"start_year", "end_year"}, "sample")
    if not spec.sample_start_year <= spec.sample_end_year <= spec.publication_year:
        raise SpecError("need sample start_year <= end_year <= publication_year")
    return spec
