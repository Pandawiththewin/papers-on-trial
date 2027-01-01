import copy

import pytest
import yaml

from pot.market.spec import SeriesNeed, load_market_spec
from pot.trial.spec import SpecError

GOOD = {
    "paper_id": "demo",
    "title": "Demo",
    "kind": "market",
    "calendar": "daily",
    "series": [{"name": "mkt", "lag": 0}, {"name": "earnings_yield", "lag": 3}],
    "events": ["fomc"],
    "judged": "alpha",
    "sample": {"start_year": 1965, "end_year": 1975},
    "publication_year": 1976,
    "sign": 1,
    "rules": [{"id": "R1", "text": "Hold.", "source": "p. 1", "basis": "stated"}],
    "ambiguities": [],
}


def load(tmp_path, change=lambda raw: None):
    raw = copy.deepcopy(GOOD)
    change(raw)
    path = tmp_path / "spec.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return load_market_spec(path)


def test_a_good_spec_loads(tmp_path):
    spec = load(tmp_path)
    assert (spec.paper_id, spec.calendar, spec.judged, spec.sign) == ("demo", "daily", "alpha", 1)
    assert spec.series == (SeriesNeed("mkt", 0), SeriesNeed("earnings_yield", 3))
    assert spec.events == ("fomc",)
    assert (spec.sample_start_year, spec.sample_end_year, spec.publication_year) == (1965, 1975, 1976)


def test_events_may_be_left_out(tmp_path):
    assert load(tmp_path, lambda raw: raw.pop("events")).events == ()


@pytest.mark.parametrize("key", sorted(set(GOOD) - {"events", "ambiguities"}))
def test_missing_field_is_rejected(tmp_path, key):
    with pytest.raises(SpecError, match=key):
        load(tmp_path, lambda raw: raw.pop(key))


@pytest.mark.parametrize(
    "change, message",
    [
        (lambda raw: raw.update(surprise=1), "surprise"),
        (lambda raw: raw["sample"].update(surprise=1), "surprise"),
        (lambda raw: raw["series"][0].update(surprise=1), "surprise"),
        (lambda raw: raw.update(kind="stock"), "kind"),
        (lambda raw: raw.update(calendar="weekly"), "calendar"),
        (lambda raw: raw.update(judged="sharpe"), "judged"),
        (lambda raw: raw.update(sign=0), "sign"),
        (lambda raw: raw.update(publication_year=1970), "publication_year"),
        (lambda raw: raw["series"].pop(0), "mkt"),
        (lambda raw: raw["series"][0].update(lag=1), "mkt"),
        (lambda raw: raw["series"][1].update(lag=-1), "lag"),
        (lambda raw: raw["series"][1].update(lag=1.5), "lag"),
        (lambda raw: raw["series"][1].pop("lag"), "lag"),
        (lambda raw: raw["series"].append({"name": "mkt", "lag": 0}), "twice"),
        (lambda raw: raw.update(events=["fomc", "fomc"]), "twice"),
        (lambda raw: raw.update(events="fomc"), "events"),
        (lambda raw: raw.update(rules=[]), "rules"),
        (lambda raw: raw["rules"][0].pop("source"), "source"),
        (lambda raw: raw["rules"][0].update(basis="guess"), "basis"),
    ],
)
def test_bad_field_is_rejected(tmp_path, change, message):
    with pytest.raises(SpecError, match=message):
        load(tmp_path, change)


def test_the_market_alone_is_the_default(tmp_path):
    spec = load(tmp_path)
    assert spec.traded == ("mkt",)
    assert spec.benchmark == (("mkt", 1.0),)


TWO = [{"name": "stocks", "lag": 0}, {"name": "bonds", "lag": 0}, {"name": "dy", "lag": 1}]


@pytest.mark.parametrize(
    "traded, benchmark, expected",
    [
        ("stocks", "bonds", (("stocks",), (("bonds", 1.0),))),
        (["stocks"], "stocks", (("stocks",), (("stocks", 1.0),))),
        (["stocks", "bonds"], {"stocks": 0.6, "bonds": 0.4}, (("stocks", "bonds"), (("stocks", 0.6), ("bonds", 0.4)))),
    ],
)
def test_traded_series_and_benchmark(tmp_path, traded, benchmark, expected):
    spec = load(tmp_path, lambda raw: raw.update(series=TWO, traded=traded, benchmark=benchmark))
    assert (spec.traded, dict(spec.benchmark)) == (expected[0], dict(expected[1]))


@pytest.mark.parametrize(
    "traded, benchmark, message",
    [
        (["stocks", "gold"], "stocks", "gold"),
        ("stocks", "gold", "gold"),
        ("stocks", None, "mkt"),  # the default benchmark is the market, which is not declared
        (["stocks", "stocks"], "stocks", "twice"),
        ([], "stocks", "traded"),
        ("dy", "stocks", "lag"),
        ("stocks", "dy", "lag"),
        ("stocks", {}, "benchmark"),
        ("stocks", ["stocks"], "benchmark"),
        ("stocks", {"stocks": 0.0}, "positive"),
        ("stocks", {"stocks": "60%"}, "positive"),
        ("stocks", {"stocks": float("inf")}, "positive"),
    ],
)
def test_bad_traded_series_or_benchmark_is_rejected(tmp_path, traded, benchmark, message):
    def change(raw):
        raw.update(series=TWO, traded=traded)
        if benchmark is not None:
            raw["benchmark"] = benchmark

    with pytest.raises(SpecError, match=message):
        load(tmp_path, change)
