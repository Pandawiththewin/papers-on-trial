"""paper.yaml, the record of which copy of a paper was read, and the gate of check-case that holds it to that copy."""

import copy
import hashlib
import re
import shutil
from datetime import date, datetime
from pathlib import Path

import pytest
import yaml

from pot.cli import main
from pot.trial.check_case import file_hash
from pot.trial.paper import load_paper
from pot.trial.spec import SpecError

ID = "example1900"
PDF = b"%PDF-1.4 a made-up file\r\nwith the line ends\nof both kinds\r\n"
GOOD = {
    "paper_id": ID,
    "citation": "A. Author and B. Author (1900), Title of the paper, Journal 1(2), 3-45",
    "copy": {
        "version": "published",
        "source": "author's page",
        "url": "https://example.org/paper.pdf",
        "fetched": date(2027, 1, 1),
        "supplied_by": "librarian",
        "pages": 43,
        "sha256": hashlib.sha256(PDF).hexdigest(),
        "note": "A made-up copy.",
    },
}


def load(tmp_path, change=lambda raw: None):
    raw = copy.deepcopy(GOOD)
    change(raw)
    path = tmp_path / "paper.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return load_paper(path, ID)


def test_a_good_record_loads(tmp_path):
    paper = load(tmp_path)
    assert (paper.paper_id, paper.citation) == (ID, GOOD["citation"])
    assert vars(paper.copy) == GOOD["copy"]


@pytest.mark.parametrize("change", [lambda raw: raw["copy"].pop("note"), lambda raw: raw["copy"].update(note=None)])
def test_the_note_may_be_left_out(tmp_path, change):
    assert load(tmp_path, change).copy.note == ""


@pytest.mark.parametrize("path", sorted(Path("cases").glob("*/paper.yaml")), ids=lambda path: path.parent.name)
def test_every_record_in_the_repository_loads(path):
    assert load_paper(path, path.parent.name).copy.pages > 0


def test_the_example_in_the_librarians_instructions_loads(tmp_path):
    page = Path("docs/roles/librarian.md").read_text(encoding="utf-8")
    example = re.search(r"```yaml\n(.*?)```", page, re.DOTALL)[1].replace("<the file's SHA-256>", "ab" * 32)
    (tmp_path / "paper.yaml").write_text(example, encoding="utf-8")
    assert load_paper(tmp_path / "paper.yaml", ID).copy.source == "author's page"


@pytest.mark.parametrize("version", ["published", "working paper, May 1899", "working paper, 1899-04-01", "later reprint, January 1902"])
def test_versions(tmp_path, version):
    assert load(tmp_path, lambda raw: raw["copy"].update(version=version)).copy.version == version


@pytest.mark.parametrize("key", ["paper_id", "citation", "copy"])
def test_every_field_is_needed(tmp_path, key):
    with pytest.raises(SpecError, match=f"missing '{key}' in paper"):
        load(tmp_path, lambda raw: raw.pop(key))


@pytest.mark.parametrize("key", [key for key in GOOD["copy"] if key != "note"])
def test_every_field_of_the_copy_is_needed(tmp_path, key):
    with pytest.raises(SpecError, match=f"missing '{key}' in copy"):
        load(tmp_path, lambda raw: raw["copy"].pop(key))


@pytest.mark.parametrize(
    "fields, message",
    [
        ({"comment": "x"}, "unknown settings in paper.*comment"),
        ({"paper_id": "other"}, "paper_id is other.*example1900"),
        ({"citation": " "}, "citation"),
        ({"citation": None}, "citation"),
        ({"copy": None}, "missing 'version' in copy"),
        ({"copy": "published"}, "missing 'version' in copy"),
    ],
)
def test_bad_fields_are_refused(tmp_path, fields, message):
    with pytest.raises(SpecError, match=message):
        load(tmp_path, lambda raw: raw.update(fields))


@pytest.mark.parametrize(
    "field, bad",
    [("version", bad) for bad in ("working paper", "later reprint", "reprint, 1902", "working paper, May", "working paper, 12345", None, 1900)]
    + [("source", bad) for bad in ("a course page", "", None, ["NBER"])]
    + [("url", bad) for bad in ("example.org/paper.pdf", "https://", "https://a b.org", "file:///c/paper.pdf", None)]
    + [("fetched", bad) for bad in ("1 January", 20270101, None, "2027-01-01", datetime(2027, 1, 1, 10))]
    + [("supplied_by", bad) for bad in ("reader", None, True)]
    + [("pages", bad) for bad in (0, -1, 1.5, "43", True, None)]
    + [("sha256", bad) for bad in ("0" * 63, "0" * 65, "g" * 64, "0" * 64 + "\n", 0, None)]
    + [("note", ["a"])],
)
def test_bad_fields_of_the_copy_are_refused(tmp_path, field, bad):
    with pytest.raises(SpecError, match=f"^{field} of the copy"):
        load(tmp_path, lambda raw: raw["copy"].update({field: bad}))


def test_an_unknown_field_of_the_copy_is_refused(tmp_path):
    with pytest.raises(SpecError, match="unknown settings in copy.*doi.*allowed.*'note'"):
        load(tmp_path, lambda raw: raw["copy"].update(doi="10.1/x"))


@pytest.mark.parametrize("text", ["", "just words", "- a list"])
def test_a_file_that_is_no_mapping_is_refused(tmp_path, text):
    (tmp_path / "paper.yaml").write_text(text, encoding="utf-8")
    with pytest.raises(SpecError, match="missing 'paper_id'"):
        load_paper(tmp_path / "paper.yaml", ID)


# The gate


def rewrite(path, change):
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    change(raw)
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")


def cite_a_page(raw):
    raw["paper_id"] = ID
    for rule in raw["rules"]:
        rule["source"] = "p. 999"


@pytest.fixture
def case(tmp_path):
    """A made-up case that claims to come from a paper, in a made-up repository."""
    folder = Path(shutil.copytree("cases/toy_momentum", tmp_path / "cases" / ID))
    rewrite(folder / "spec.yaml", cite_a_page)
    rewrite(folder / "targets.yaml", lambda raw: raw.update(paper_id=ID))
    (folder / "paper.yaml").write_text(yaml.safe_dump(GOOD), encoding="utf-8")
    return folder


def put_copy(case, content=PDF):
    folder = case.parents[1] / "papers" / ID
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "paper.pdf").write_bytes(content)


def gate(capsys, case, *flags):
    code = main(["check-case", str(case), "--quick", *flags])
    (line,) = [line for line in capsys.readouterr().out.splitlines() if line.startswith("paper.yaml: ")]
    return code, line.removeprefix("paper.yaml: ")


def test_without_the_copy_the_record_is_enough(capsys, case):
    assert gate(capsys, case) == (0, "PASS (published, copy not on this computer)")


def test_the_copy_must_be_the_one_recorded(capsys, case):
    put_copy(case)
    assert gate(capsys, case) == (0, "PASS (published, the copy has the recorded SHA-256)")
    rewrite(case / "paper.yaml", lambda raw: raw["copy"].update(sha256=raw["copy"]["sha256"].upper()))
    assert gate(capsys, case)[0] == 0
    put_copy(case, PDF.replace(b"\r\n", b"\n"))
    code, line = gate(capsys, case)
    assert code == 1 and line.startswith("FAIL") and "SHA-256" in line


def test_a_case_from_a_paper_needs_the_record(capsys, case):
    (case / "paper.yaml").unlink()
    assert gate(capsys, case) == (1, "FAIL (paper.yaml is missing, and the rules cite pages)")


def test_one_rule_with_a_page_is_enough_to_need_it(capsys, case):
    (case / "paper.yaml").unlink()
    rewrite(case / "spec.yaml", lambda raw: raw["rules"][0].update(source="synthetic example"))
    assert gate(capsys, case)[0] == 1


def test_a_made_up_case_needs_none(capsys):
    assert gate(capsys, "cases/toy_momentum") == (0, "not run (a made-up case has no paper)")


def test_a_record_in_a_made_up_case_is_still_checked(capsys, tmp_path):
    case = Path(shutil.copytree("cases/toy_momentum", tmp_path / "case"))
    (case / "paper.yaml").write_text("paper_id: toy_momentum\n", encoding="utf-8")
    assert gate(capsys, case) == (1, "FAIL (missing 'citation' in paper)")


def test_a_record_that_does_not_load_fails(capsys, case):
    rewrite(case / "paper.yaml", lambda raw: raw.update(paper_id="other"))
    code, line = gate(capsys, case)
    assert code == 1 and "paper_id is other" in line


@pytest.mark.parametrize("version", ["working paper, May 1899", "later reprint, January 1902"])
def test_the_targets_come_from_the_same_version(capsys, case, version):
    rewrite(case / "targets.yaml", lambda raw: raw.update(version_read=version))
    assert gate(capsys, case) == (1, f'FAIL (the copy is "published", but targets.yaml was read from "{version}")')
    rewrite(case / "paper.yaml", lambda raw: raw["copy"].update(version=version))
    assert gate(capsys, case)[0] == 0


def test_without_targets_only_the_targets_gate_fails(capsys, case):
    (case / "targets.yaml").unlink()
    assert gate(capsys, case) == (1, "PASS (published, copy not on this computer)")


def test_the_record_is_frozen_with_the_rest(capsys, case, monkeypatch):
    from pot import cli
    from pot.battery.run import BatteryReport, CheckResult

    monkeypatch.setattr(cli, "_battery_report", lambda case_dir: BatteryReport((CheckResult("lint", "pass"),)))
    assert main(["freeze-case", str(case)]) == 0
    frozen = yaml.safe_load((case / "frozen.yaml").read_text(encoding="utf-8"))
    assert set(frozen) == {"spec.yaml", "signal.py", "targets.yaml", "paper.yaml"}

    def frozen_line():
        code = main(["check-case", str(case), "--quick"])
        (line,) = [line for line in capsys.readouterr().out.splitlines() if line.startswith("frozen files: ")]
        return code, line.removeprefix("frozen files: ")

    capsys.readouterr()
    assert frozen_line() == (0, "PASS (4 files unchanged since the freeze)")
    rewrite(case / "paper.yaml", lambda raw: raw["copy"].update(note="Another note."))
    assert frozen_line() == (1, "FAIL (paper.yaml changed since the freeze)")
    (case / "paper.yaml").unlink()
    assert frozen_line() == (1, "FAIL (paper.yaml is missing)")


def test_a_record_that_came_after_the_freeze_is_named(capsys, case):
    hashes = {name: file_hash(case / name) for name in ("spec.yaml", "signal.py", "targets.yaml")}
    (case / "frozen.yaml").write_text(yaml.safe_dump(hashes), encoding="utf-8")
    assert main(["check-case", str(case), "--quick"]) == 1
    assert "frozen files: FAIL (paper.yaml is not in frozen.yaml)" in capsys.readouterr().out.splitlines()
