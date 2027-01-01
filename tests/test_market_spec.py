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
