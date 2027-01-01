"""The rules and the open points of a spec.yaml: the same checks for stock and for market cases."""

from pathlib import Path

import pytest
import yaml

from pot.market.spec import load_market_spec
from pot.trial.spec import SpecError, load_spec

KINDS = {"stock": ("cases/toy_momentum", load_spec), "market": ("cases/toy_trend", load_market_spec)}
OPEN_POINT = {
    "id": "A1",
    "text": "The paper does not say when in the month it buys.",
    "options": ["at the month end", "a day later"],
    "choice": "at the month end",
    "reason": "The simplest reading.",
    "source": "p. 12, section 2",
}


@pytest.fixture(params=sorted(KINDS))
def load(request, tmp_path):
    folder, loader = KINDS[request.param]

    def load(change):
        raw = yaml.safe_load((Path(folder) / "spec.yaml").read_text(encoding="utf-8"))
        raw["ambiguities"] = [dict(OPEN_POINT), {**OPEN_POINT, "id": "A2"}]
        change(raw)
        path = tmp_path / "spec.yaml"
        path.write_text(yaml.safe_dump(raw), encoding="utf-8")
        return loader(path)

    return load


def test_good_rules_and_open_points_are_kept(load):
    spec = load(lambda raw: None)
    assert [rule["id"] for rule in spec.rules] == ["R1", "R2"]
    assert spec.ambiguities == (OPEN_POINT, {**OPEN_POINT, "id": "A2"})


@pytest.mark.parametrize("empty", [[], None])
def test_there_may_be_no_open_points(load, empty):
    assert load(lambda raw: raw.update(ambiguities=empty)).ambiguities == ()


@pytest.mark.parametrize(
    "source",
    ["p. 889", "pp. 12-13", "Table 3, p. 889", "section 2 (pp. 65 to 66), footnote 4", "p. A-3", "p. IA.7", "synthetic example, no paper"],
)
def test_sources_that_name_a_page(load, source):
    def change(raw):
        raw["rules"][0]["source"] = source
        raw["ambiguities"][0]["source"] = source

    assert load(change).rules[0]["source"] == source


@pytest.mark.parametrize("source", ["Table 3", "page", "p.", "the paper, 889", "step. 3", "no paper, synthetic example", "", None, 889])
@pytest.mark.parametrize("part, name", [("rules", "R2"), ("ambiguities", "A2")])
def test_a_source_without_a_page_is_refused(load, part, name, source):
    with pytest.raises(SpecError, match=f"source of .*{name}"):
        load(lambda raw: raw[part][1].update(source=source))


@pytest.mark.parametrize("bad", ["1", "r1", "R0", "R01", "R1a", "Rule 1", "A1", "R2\n", 1, None])
def test_rule_ids_have_one_form(load, bad):
    with pytest.raises(SpecError, match="id .*R1, R2"):
        load(lambda raw: raw["rules"][0].update(id=bad))


@pytest.mark.parametrize("bad", ["1", "a1", "R1", "A0", None])
def test_ambiguity_ids_have_one_form(load, bad):
    with pytest.raises(SpecError, match="id .*A1, A2"):
        load(lambda raw: raw["ambiguities"][0].update(id=bad))


@pytest.mark.parametrize("part, name", [("rules", "R2"), ("ambiguities", "A2")])
def test_an_id_is_used_once(load, part, name):
    with pytest.raises(SpecError, match=f"{name}.*twice"):
        load(lambda raw: raw[part][0].update(id=name))


@pytest.mark.parametrize(
    "part, field",
    [("rules", field) for field in ("id", "text", "source", "basis")] + [("ambiguities", field) for field in OPEN_POINT],
)
def test_every_field_is_needed(load, part, field):
    with pytest.raises(SpecError, match=f"missing '{field}'"):
        load(lambda raw: raw[part][1].pop(field))


@pytest.mark.parametrize("part, field", [("rules", "text"), ("ambiguities", "text"), ("ambiguities", "choice"), ("ambiguities", "reason")])
@pytest.mark.parametrize("bad", ["", "  ", None, ["a"]])
def test_texts_are_not_empty(load, part, field, bad):
    with pytest.raises(SpecError, match=field):
        load(lambda raw: raw[part][0].update({field: bad}))


@pytest.mark.parametrize("bad", [[], ["one"], "one, two", None, ["one", ""], ["one", "one"]])
def test_an_open_point_has_at_least_two_options(load, bad):
    with pytest.raises(SpecError, match="options of .*A1"):
        load(lambda raw: raw["ambiguities"][0].update(options=bad))


def test_numbers_are_allowed_as_options_and_choice(load):
    assert load(lambda raw: raw["ambiguities"][0].update(options=[5, 10], choice=10)).ambiguities[0]["choice"] == 10


@pytest.mark.parametrize("bad", ["guess", "Stated", "", None])
def test_basis_is_one_of_two_words(load, bad):
    with pytest.raises(SpecError, match="basis of rule R1"):
        load(lambda raw: raw["rules"][0].update(basis=bad))


@pytest.mark.parametrize("part", ["rules", "ambiguities"])
def test_unknown_fields_and_wrong_shapes_are_refused(load, part):
    with pytest.raises(SpecError, match="unknown.*comment"):
        load(lambda raw: raw[part][0].update(comment="x"))
    with pytest.raises(SpecError, match=f"{part} must be a list"):
        load(lambda raw: raw.update({part: {"R1": "x"}}))
    with pytest.raises(SpecError, match="missing 'id'"):
        load(lambda raw: raw.update({part: ["just text"]}))


@pytest.mark.parametrize("empty", [[], None])
def test_there_must_be_a_rule(load, empty):
    with pytest.raises(SpecError, match="rules must"):
        load(lambda raw: raw.update(rules=empty))
