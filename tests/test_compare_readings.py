"""python -m pot compare-readings: two readings of one paper, side by side."""

import copy
import shutil
from dataclasses import fields
from pathlib import Path

import pytest
import yaml

from pot.cli import main
from pot.market.spec import MarketSpec
from pot.trial import compare_readings as comparing
from pot.trial.spec import AccountsSpec, CaseSpec

CLAIM = {
    "id": "T1",
    "text": "The top third less the bottom third.",
    "source": "Table 99, p. 999",
    "sample": {"start": 190001, "end": 190912},
    "value": 0.0123,
    "unit": "monthly_return",
    "t_statistic": 4.56,
    "matches_spec": "exact",
    "note": "",
}


def rewrite(path, change):
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    change(raw)
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")


def readings_of(toy, folder):
    for reader in "ab":
        target = folder / "readings" / reader
        target.mkdir(parents=True)
        for name in ("spec.yaml", "targets.yaml", "decisions.md"):
            shutil.copy(Path(toy) / name, target)
    return folder


@pytest.fixture
def case(tmp_path):
    return readings_of("cases/toy_momentum", tmp_path)


@pytest.fixture
def change(case):
    """change(reader, file, function): edit one file of one reading."""
    return lambda reader, file, function: rewrite(case / "readings" / reader / file, function)


def compare(capsys, case):
    """The comparison as written, after checking that the same text was printed."""
    code = main(["compare-readings", str(case)])
    printed = capsys.readouterr().out
    assert code == 0
    text = (case / "agreement.yaml").read_bytes().decode("utf-8")
    assert text in printed and "\r" not in text
    return yaml.safe_load(text)


def claims(*changes, primary=None):
    """A change of targets.yaml: one claim for each of these, numbered from T1."""
    rows = [{**copy.deepcopy(CLAIM), "id": f"T{number}", **each} for number, each in enumerate(changes, start=1)]
    return lambda raw: raw.update(claims=rows, primary=primary or "T1")


@pytest.mark.parametrize("toy", sorted(path.as_posix() for path in Path("cases").glob("toy_*")))
def test_equal_readings_agree_on_everything(capsys, tmp_path, toy):
    found = compare(capsys, readings_of(toy, tmp_path))
    total = len(found["fields"])
    assert found["fields_agree"] == f"{total} of {total}" and total > 10
    assert all(field == {"agree": True} for field in found["fields"].values())
    numbers = found["numbers"]
    assert numbers["same_in_both"] == numbers["claims"]["a"] == numbers["claims"]["b"] >= 1
    assert numbers["in_conflict"] == 0 and numbers["only_in_one"] == {"a": 0, "b": 0}
    assert numbers["same_primary_number"] is True


def test_a_field_that_differs_is_shown_with_both_values(capsys, case, change):
    change("b", "spec.yaml", lambda raw: raw.update(universe={"base": "ff_common", "exchanges": ["A", "N"], "min_price": 5}))
    change("b", "spec.yaml", lambda raw: raw["signal"].update(sign=-1))
    found = compare(capsys, case)
    total = len(found["fields"])
    assert found["fields_agree"] == f"{total - 3} of {total}"
    assert {name: field for name, field in found["fields"].items() if not field["agree"]} == {
        "signal.sign": {"agree": False, "a": 1, "b": -1},
        "universe.exchanges": {"agree": False, "a": ["N", "A", "Q"], "b": ["N", "A"]},
        "universe.min_price": {"agree": False, "a": None, "b": 5.0},
    }


def test_two_ways_to_write_the_same_rule_agree(capsys, case, change):
    """What counts is what the engine does, so a default may be written out and a list may have another order."""
    accounts = {"annual": {"timing": "june", "items": ["at", "ceq"]}}
    change("a", "spec.yaml", lambda raw: raw.update(accounts=accounts, universe="ff_common"))
    change("b", "spec.yaml", lambda raw: raw.update(accounts=accounts, universe={"base": "ff_common", "exchanges": ["Q", "N", "A"]}))
    change("b", "spec.yaml", lambda raw: raw["accounts"]["annual"].update(items=["ceq", "at"]))
    change("b", "spec.yaml", lambda raw: raw["portfolio"].pop("rebalance"))
    change("b", "spec.yaml", lambda raw: raw["portfolio"].update(sort="quantiles", formation_months="all", holding_months=1))
    found = compare(capsys, case)
    assert all(field["agree"] for field in found["fields"].values())


def test_accounts_in_one_reading_only(capsys, case, change):
    change("b", "spec.yaml", lambda raw: raw.update(accounts={"quarterly": {"items": ["ibq"]}}))
    found = compare(capsys, case)["fields"]
    assert found["accounts.quarterly.items"] == {"agree": False, "a": None, "b": ["ibq"]}
    assert found["accounts.annual.items"] == found["accounts.annual.timing"] == {"agree": True}


def test_rules_open_points_and_the_title_are_only_counted(capsys, case, change):
    change("b", "spec.yaml", lambda raw: raw.update(title="Another title", rules=raw["rules"][:1]))
    found = compare(capsys, case)
    assert found["rules"] == {"a": 2, "b": 1} and found["open_points"] == {"a": 0, "b": 0}
    assert all(field["agree"] for field in found["fields"].values())
    assert not {"title", "rules", "ambiguities"} & set(found["fields"])


def test_every_field_of_the_loaders_is_compared():
    """A field that is added to a spec later must be added to the comparison too."""
    left_out = {"rules", "ambiguities", "title"}
    for cls, table in ((CaseSpec, comparing.STOCK_FIELDS), (MarketSpec, comparing.MARKET_FIELDS)):
        used = {path.split(".")[0] for path in table.values()}
        assert used - {"kind"} == {field.name for field in fields(cls)} - left_out - {"kind"}
    used = {path.removeprefix("accounts.") for path in comparing.STOCK_FIELDS.values() if path.startswith("accounts.")}
    assert used == {field.name for field in fields(AccountsSpec)}


def test_a_stock_and_a_market_reading(capsys, case, tmp_path):
    for name in ("spec.yaml", "targets.yaml"):
        shutil.copy(Path("cases/toy_trend") / name, case / "readings" / "b")
    found = compare(capsys, case)["fields"]
    assert found["kind"] == {"agree": False, "a": "stock", "b": "market"}
    assert found["universe.min_price"] == {"agree": False, "a": None, "b": "no such field in a market case"}
    assert found["events"] == {"agree": False, "a": "no such field in a stock case", "b": None}


# The numbers


def test_same_conflicting_and_single_numbers(capsys, case, change):
    other_years = {"start": 190001, "end": 190412}
    change("a", "targets.yaml", claims({}, {"value": 0.02}, {"sample": other_years}))
    change("b", "targets.yaml", claims({"value": 0.03}, {}, {"sample": other_years, "source": "p. 77"}, {"unit": "slope"}, primary="T2"))
    numbers = compare(capsys, case)["numbers"]
    assert numbers["claims"] == {"a": 3, "b": 4}
    assert numbers["same_in_both"] == 2  # the third of each is the same number, although the pages differ
    assert numbers["in_conflict"] == 1
    assert numbers["conflicts"] == [{"a": ["T2"], "b": ["T1"], "source_a": ["Table 99, p. 999"], "source_b": ["Table 99, p. 999"]}]
    assert numbers["only_in_one"] == {"a": 0, "b": 1} and numbers["ids_only_in_one"] == {"a": [], "b": ["T4"]}
    assert numbers["same_primary_number"] is True


@pytest.mark.parametrize(
    "other, same, conflict",
    [
        ({"text": "Other words.", "matches_spec": "close", "note": "x", "source": "p. 5"}, 1, 0),
        ({"value": 0.0124}, 0, 1),
        ({"t_statistic": 4.57}, 0, 1),
        ({"t_statistic": None}, 0, 1),
        ({"unit": "annual_return"}, 0, 0),
        ({"sample": {"start": 190001, "end": 190911}}, 0, 0),
        ({"value": 0.0124, "source": "Table 99, p. 99"}, 0, 0),
        ({"value": 0.0124, "source": "Table 98, pp. 998-1001"}, 0, 1),
        ({"value": 0.0124, "source": "p. 998 and p. 999"}, 0, 1),
        ({"value": 0.0124, "source": "p. A-999"}, 0, 0),
        ({"value": 0.0124, "source": "pp. 999-05"}, 0, 1),
        ({"value": 0.0124, "source": "pp. 990\u2013999"}, 0, 1),
    ],
)
def test_when_two_numbers_are_the_same_and_when_they_conflict(capsys, case, change, other, same, conflict):
    change("a", "targets.yaml", claims({}))
    change("b", "targets.yaml", claims(other))
    numbers = compare(capsys, case)["numbers"]
    assert (numbers["same_in_both"], numbers["in_conflict"]) == (same, conflict)
    alone = 1 - same - conflict
    assert numbers["only_in_one"] == {"a": alone, "b": alone}
    assert numbers["same_primary_number"] is bool(same)


def test_a_number_is_matched_once(capsys, case, change):
    """Reading a has one number twice, for two portfolios. Reading b has it once."""
    change("a", "targets.yaml", claims({"source": "p. 5"}, {}))
    change("b", "targets.yaml", claims({}))
    numbers = compare(capsys, case)["numbers"]
    assert numbers["same_in_both"] == 1 and numbers["ids_only_in_one"] == {"a": ["T1"], "b": []}  # the same page goes first


def test_several_differing_numbers_of_one_table_are_listed_together(capsys, case, change):
    """The script cannot know which belongs to which, so it does not guess."""
    change("a", "targets.yaml", claims({}, {"value": 0.01}, {"value": 0.02}))
    change("b", "targets.yaml", claims({}, {"value": 0.03}))
    numbers = compare(capsys, case)["numbers"]
    assert [(row["a"], row["b"]) for row in numbers["conflicts"]] == [(["T2", "T3"], ["T2"])]
    assert numbers["in_conflict"] == 1 and numbers["only_in_one"] == {"a": 0, "b": 0}


def test_different_primary_numbers(capsys, case, change):
    change("a", "targets.yaml", claims({}, {"value": 0.02}, primary="T1"))
    change("b", "targets.yaml", claims({}, {"value": 0.02}, primary="T2"))
    numbers = compare(capsys, case)["numbers"]
    assert numbers["same_in_both"] == 2 and numbers["same_primary_number"] is False


# The file


def test_the_same_readings_give_the_same_bytes(capsys, case, change):
    change("b", "spec.yaml", lambda raw: raw["signal"].update(sign=-1))
    compare(capsys, case)
    first = (case / "agreement.yaml").read_bytes()
    for reader in "ab":  # the same content with the keys of the files in another order
        for file in ("spec.yaml", "targets.yaml"):
            path = case / "readings" / reader / file
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
            path.write_text(yaml.safe_dump(dict(reversed(raw.items())), sort_keys=False), encoding="utf-8")
    compare(capsys, case)
    assert (case / "agreement.yaml").read_bytes() == first
    lines = first.decode().splitlines()
    assert lines[1].startswith("fields_agree: ") and " of " in lines[1]
    assert [line.split(":")[0] for line in lines if line[0] not in " #-"] == ["fields_agree", "fields", "rules", "open_points", "numbers"]


@pytest.mark.parametrize("reader", ["a", "b"])
@pytest.mark.parametrize("file", ["spec.yaml", "targets.yaml", "decisions.md"])
def test_a_missing_file_is_named_and_nothing_is_written(capsys, case, reader, file):
    (case / "readings" / reader / file).unlink()
    assert main(["compare-readings", str(case)]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert lines == [f"readings/{reader}/{file}: {file} is missing", "compare-readings: FAIL, nothing was written"]
    assert not (case / "agreement.yaml").exists()


def test_a_file_that_is_refused_is_named_with_the_reason(capsys, case, change):
    change("a", "targets.yaml", lambda raw: raw.update(primary="T9"))
    change("b", "spec.yaml", lambda raw: raw.update(colour="red"))
    (case / "agreement.yaml").write_text("old\n", encoding="utf-8")
    assert main(["compare-readings", str(case)]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "readings/a/targets.yaml: primary must be the id of a claim"
    assert lines[1].startswith("readings/b/spec.yaml: unknown settings in spec: ['colour']") and len(lines) == 3
    assert (case / "agreement.yaml").read_text(encoding="utf-8") == "old\n"


def test_a_case_without_readings(capsys):
    assert main(["compare-readings", "cases/toy_momentum"]) == 1
    assert "readings/a/spec.yaml: spec.yaml is missing" in capsys.readouterr().out
