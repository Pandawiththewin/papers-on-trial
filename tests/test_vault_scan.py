from pathlib import Path

import pytest
from vault_reports import check_report, sealed_report

from pot.synth.canary import CANARY_WORD, canary_table, new_marks
from pot.vault.report import to_bytes
from pot.vault.scan import is_cusip, scan_tree

REPO = Path(__file__).resolve().parents[1]


def with_check_digit(first_eight):
    return next(first_eight + str(digit) for digit in range(10) if is_cusip(first_eight + str(digit)))


def rules(folder, **options):
    return {(finding.path, finding.rule) for finding in scan_tree(folder, **options)}


def test_check_digit_on_a_public_example():
    # Apple's CUSIP, printed in its own filings.
    assert is_cusip("037833100")
    assert not is_cusip("037833101")


def test_the_repository_is_clean():
    assert scan_tree(REPO) == []


def test_reports_are_clean(tmp_path):
    (tmp_path / "a.json").write_bytes(to_bytes(check_report()))
    (tmp_path / "b.json").write_bytes(to_bytes(sealed_report()))
    assert scan_tree(tmp_path) == []


def test_the_build_agents_own_checkouts_are_scanned_from_inside_only(tmp_path):
    # .claude holds other checkouts of this repository. Each one's own suite scans it, and git ignores the folder.
    for folder in (tmp_path / ".claude" / "worktrees" / "one", tmp_path / "kept"):
        folder.mkdir(parents=True)
        (folder / "note.txt").write_text(f"see {CANARY_WORD.lower()}", encoding="utf-8")
    assert rules(tmp_path, canaries_only=True) == {("kept/note.txt", "canary")}
    assert rules(tmp_path / ".claude", canaries_only=True) == {("worktrees/one/note.txt", "canary")}


def test_a_canary_is_found_in_any_kind_of_file(tmp_path):
    marks = new_marks()
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "note.txt").write_text(f"see {CANARY_WORD.lower()}", encoding="utf-8")
    (tmp_path / "blob.bin").write_bytes(b"\x00\x01" + marks.tag.encode() + b"\x00")
    (tmp_path / "number.txt").write_text(f"mean 0.0123{marks.digits}", encoding="utf-8")
    (tmp_path / "id.txt").write_text(f"stock {marks.stock_prefix}017 fell", encoding="utf-8")
    (tmp_path / "fine.txt").write_text("nothing here", encoding="utf-8")
    found = rules(tmp_path, marks=marks, canaries_only=True)
    assert found == {(name, "canary") for name in ("blob.bin", "number.txt", "id.txt")}
    # Without one drill's marks, or in a full scan, the general test word counts as well.
    assert rules(tmp_path, canaries_only=True) == {("sub/note.txt", "canary")}
    assert ("sub/note.txt", "canary") in rules(tmp_path, marks=marks)


def test_a_canary_in_a_file_name_is_found(tmp_path):
    marks = new_marks()
    (tmp_path / f"{marks.tag}.txt").write_text("x", encoding="utf-8")
    assert len(scan_tree(tmp_path, marks=marks)) == 1


def test_rows_are_found_without_knowing_the_marks(tmp_path):
    table = canary_table(new_marks(), n_stocks=5, n_months=24).drop(columns="IssuerNm")
    table.to_csv(tmp_path / "rows.csv", index=False)
    assert ("rows.csv", "rows-under-an-identifier-header") in rules(tmp_path)


@pytest.mark.parametrize(
    "text,rule",
    [
        ("\n".join(f"{10001 + i} 2001-0{i + 1}-28 0.0{i} 12.5" for i in range(3)), "rows-with-a-stock-number-and-a-date"),
        ("\n".join(f"{10001 + i},20010{i + 1},0.0{i},12.5" for i in range(3)), "rows-with-a-stock-number-and-a-date"),
        ("[1250000 rows x 14 " + "columns]", "printed-table"),
        (" ".join(with_check_digit(f"1234567{i}") for i in range(3)), "cusips"),
    ],
    # Named, because pytest writes test ids to .pytest_cache, which the scan of this repository reads.
    ids=["rows-with-spaces", "rows-with-commas", "printed-table", "cusips"],
)
def test_typical_pastes_are_found(tmp_path, text, rule):
    (tmp_path / "a.txt").write_text(text, encoding="utf-8")
    assert ("a.txt", rule) in rules(tmp_path)


def test_data_files_are_found_by_name_and_by_content(tmp_path):
    (tmp_path / "a.parquet").write_bytes(b"x")
    (tmp_path / "b.txt").write_bytes(b"PAR1xxxx")
    assert rules(tmp_path) == {("a.parquet", "data-file"), ("b.txt", "data-file")}


def test_findings_hold_no_content(tmp_path):
    marks = new_marks()
    (tmp_path / "a.txt").write_text(f"{marks.tag} {CANARY_WORD}", encoding="utf-8")
    assert marks.tag not in repr(scan_tree(tmp_path, marks=marks))
