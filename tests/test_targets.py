import copy
import re
from pathlib import Path

import pytest
import yaml

from pot.trial.spec import SpecError
from pot.trial.targets import load_targets

CLAIM = {
    "id": "T1",
    "text": "Average monthly return of the top third less the bottom third, equal weights.",
    "source": "Table 99, p. 999",
    "sample": {"start": 190001, "end": 190912},
    "value": 0.0123,
    "unit": "monthly_return",
    "t_statistic": 4.56,
    "matches_spec": "exact",
    "note": "",
}
GOOD = {
    "paper_id": "demo",
    "version_read": "published",
    "evidence": "portfolio",
    "primary": "T1",
    "claims": [CLAIM, {**CLAIM, "id": "T2", "value": 1, "unit": "slope", "t_statistic": None, "matches_spec": "different", "note": "A slope."}],
}


def load(tmp_path, change=lambda raw: None, paper_id="demo"):
    raw = copy.deepcopy(GOOD)
    change(raw)
    path = tmp_path / "targets.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return load_targets(path, paper_id)


def test_good_targets_load(tmp_path):
    targets = load(tmp_path, lambda raw: raw.update(primary="T2"))
    assert (targets.paper_id, targets.version_read, targets.evidence) == ("demo", "published", "portfolio")
    first, second = targets.claims
    assert (first.id, first.start, first.end, first.value, first.unit) == ("T1", 190001, 190912, 0.0123, "monthly_return")
    assert (first.t_statistic, first.matches_spec, first.source) == (4.56, "exact", "Table 99, p. 999")
    assert (second.t_statistic, second.value, second.matches_spec) == (None, 1.0, "different")
    assert targets.primary == second


def test_the_example_in_the_readers_instructions_loads(tmp_path):
    """The page is the authority on the format, so its own example must pass as it stands."""
    page = Path("docs/roles/reader.md").read_text(encoding="utf-8")
    example = re.search(r"```yaml\n(.*?)```", page, re.DOTALL)[1]
    path = tmp_path / "targets.yaml"
    path.write_text(example, encoding="utf-8")
    assert load_targets(path, "example1900").primary.id == "T1"


@pytest.mark.parametrize("word", ["no", "yes", "false"])
def test_a_true_or_false_is_no_match(tmp_path, word):
    """YAML reads a bare no as false, so the message names the words that are allowed."""
    path = tmp_path / "targets.yaml"
    path.write_text(yaml.safe_dump(GOOD).replace("matches_spec: different", f"matches_spec: {word}"), encoding="utf-8")
    with pytest.raises(SpecError, match="matches_spec of claim T2.*'exact', 'close', 'different'"):
        load_targets(path, "demo")


@pytest.mark.parametrize("words", ["published", "working paper, May 2006", "working paper, 1999-04-01", "later reprint, January 1902"])
def test_versions(tmp_path, words):
    assert load(tmp_path, lambda raw: raw.update(version_read=words)).version_read == words


@pytest.mark.parametrize("evidence", ["portfolio", "regression", "event_study"])
def test_kinds_of_evidence(tmp_path, evidence):
    assert load(tmp_path, lambda raw: raw.update(evidence=evidence)).evidence == evidence


@pytest.mark.parametrize("key", sorted(GOOD))
def test_every_field_is_needed(tmp_path, key):
    with pytest.raises(SpecError, match=f"missing '{key}'"):
        load(tmp_path, lambda raw: raw.pop(key))


@pytest.mark.parametrize("key", sorted(CLAIM))
def test_every_field_of_a_claim_is_needed(tmp_path, key):
    with pytest.raises(SpecError, match=f"missing '{key}' in claim number 2"):
        load(tmp_path, lambda raw: raw["claims"][1].pop(key))


@pytest.mark.parametrize(
    "fields, message",
    [
        ({"comment": "x"}, "unknown.*comment"),
        ({"paper_id": "other"}, "paper_id.*other.*demo"),
        ({"version_read": "working paper"}, "version_read"),
        ({"version_read": "the published one"}, "version_read"),
        ({"version_read": "later reprint"}, "version_read"),
        ({"version_read": None}, "version_read"),
        ({"evidence": "portfolios"}, "evidence"),
        ({"evidence": ["portfolio"]}, "evidence"),
        ({"primary": "T3"}, "primary.*claim"),
        ({"primary": None}, "primary.*claim"),
        ({"claims": []}, "claims"),
        ({"claims": None}, "claims"),
        ({"claims": {"T1": CLAIM}}, "claims must be a list"),
    ],
)
def test_bad_fields_are_refused(tmp_path, fields, message):
    with pytest.raises(SpecError, match=message):
        load(tmp_path, lambda raw: raw.update(fields))


@pytest.mark.parametrize(
    "fields, message",
    [
        ({"comment": "x"}, "unknown.*claim number 1.*comment"),
        ({"id": "1"}, "id .*T1, T2"),
        ({"id": "T2"}, "T2.*twice"),
        ({"text": ""}, "text of claim T1"),
        ({"source": "Table 99"}, "source of claim T1"),
        ({"sample": {"start": 1900, "end": 190912}}, "sample start of claim T1.*yyyymm"),
        ({"sample": {"start": 190013, "end": 190912}}, "sample start of claim T1.*yyyymm"),
        ({"sample": {"start": 190000, "end": 190912}}, "sample start of claim T1.*yyyymm"),
        ({"sample": {"start": 190001, "end": "190912"}}, "sample end of claim T1.*yyyymm"),
        ({"sample": {"start": 190001, "end": 19091231}}, "sample end of claim T1.*yyyymm"),
        ({"sample": {"start": 191001, "end": 190912}}, "sample of claim T1.*before"),
        ({"sample": {"start": 190001}}, "missing 'end'"),
        ({"sample": {"start": 190001, "end": 190912, "months": 9}}, "unknown.*months"),
        ({"sample": None}, "missing 'start'"),
        ({"value": 1.99}, "value of claim T1.*percent"),
        ({"value": -0.51}, "value of claim T1.*percent"),
        ({"value": 23.0, "unit": "annual_return"}, "value of claim T1.*percent"),
        ({"value": "0.0123"}, "value of claim T1.*number"),
        ({"value": "1.99%"}, "value of claim T1.*number"),
        ({"value": None}, "value of claim T1.*number"),
        ({"value": True}, "value of claim T1.*number"),
        ({"value": float("nan")}, "value of claim T1.*number"),
        ({"unit": "percent"}, "unit of claim T1"),
        ({"t_statistic": "4.56"}, "t_statistic of claim T1"),
        ({"t_statistic": float("inf")}, "t_statistic of claim T1"),
        ({"t_statistic": False}, "t_statistic of claim T1"),
        ({"matches_spec": "no"}, "matches_spec of claim T1"),
        ({"matches_spec": "yes"}, "matches_spec of claim T1"),
        ({"matches_spec": True}, "matches_spec of claim T1"),
        ({"matches_spec": 0}, "matches_spec of claim T1"),
        ({"matches_spec": None}, "matches_spec of claim T1"),
        ({"note": ["a"]}, "note of claim T1"),
        ({"matches_spec": "close", "note": " "}, "note of claim T1.*close"),
    ],
)
def test_bad_claims_are_refused(tmp_path, fields, message):
    with pytest.raises(SpecError, match=message):
        load(tmp_path, lambda raw: raw["claims"][0].update(fields))


def test_limits_that_are_still_allowed(tmp_path):
    for fields in ({"value": 0.5}, {"value": -0.5}, {"value": 1.2, "unit": "annual_return"}, {"value": -40, "unit": "slope"}):
        assert load(tmp_path, lambda raw: raw["claims"][0].update(fields)).primary.value == fields["value"]


def test_a_sample_may_be_a_single_month(tmp_path):
    claim = load(tmp_path, lambda raw: raw["claims"][0].update(sample={"start": 198710, "end": 198710})).primary
    assert (claim.start, claim.end) == (198710, 198710)


def test_an_empty_note_is_an_empty_text(tmp_path):
    assert load(tmp_path, lambda raw: raw["claims"][0].update(note=None)).primary.note == ""


def test_only_the_primary_claim_must_explain_a_difference(tmp_path):
    assert load(tmp_path, lambda raw: raw["claims"][1].update(matches_spec="close", note="")).claims[1].note == ""


@pytest.mark.parametrize("text", ["", "just words", "- a list"])
def test_a_file_that_is_no_mapping_is_refused(tmp_path, text):
    (tmp_path / "targets.yaml").write_text(text, encoding="utf-8")
    with pytest.raises(SpecError, match="missing 'paper_id'"):
        load_targets(tmp_path / "targets.yaml", "demo")
