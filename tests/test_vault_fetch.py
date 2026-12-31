import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import pytest
from vault_keys import make_key
from vault_reports import error_report, refused_report

from pot.cli import main
from pot.vault.fetch import ALREADY_THERE, COPIED, fetch, verify_released
from pot.vault.report import to_bytes
from pot.vault.sign import sign_file

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture
def place(tmp_path):
    """A repository with a public key, an outbox, and a function that signs a file into the outbox."""
    repository, outbox = tmp_path / "repository", tmp_path / "outbox"
    shutil.copytree(REPO / "cases" / "toy_momentum", repository / "cases" / "toy_momentum")
    (repository / "protocol").mkdir()
    outbox.mkdir()
    key, signers = make_key(tmp_path / "vault")
    shutil.copy(signers, repository / "protocol" / "release_signers")

    def put(data, name="r-20270203-210.json", with_key=key):
        (outbox / name).write_bytes(data)
        sign_file(outbox / name, with_key)

    return repository, outbox, put


def statuses(repository, outbox):
    return [outcome.status for outcome in fetch(outbox, repository)]


def test_a_good_report_is_copied_once_and_stays_verified(place):
    repository, outbox, put = place
    put(to_bytes(error_report()))
    assert statuses(repository, outbox) == [COPIED]
    copied = repository / "results" / "released" / "toy_momentum" / "checks" / "r-20270203-210.json"
    assert copied.read_bytes() == to_bytes(error_report())
    assert verify_released(repository) == []
    assert statuses(repository, outbox) == [ALREADY_THERE]


def test_a_copy_shows_the_day_and_not_the_time(place):
    repository, outbox, put = place
    put(to_bytes(error_report()))
    fetch(outbox, repository)
    midnight = datetime(2027, 2, 3, tzinfo=timezone.utc).timestamp()
    copies = [path for path in (repository / "results").rglob("*") if path.is_file()]
    assert len(copies) == 2
    assert {(path.stat().st_mtime, path.stat().st_atime) for path in copies} == {(midnight, midnight)}


def test_a_signed_report_never_replaces_another(place):
    repository, outbox, put = place
    put(to_bytes(error_report()))
    fetch(outbox, repository)
    put(to_bytes(refused_report()))  # same run id, other content
    assert statuses(repository, outbox) == ["a different report is already there"]


def test_a_change_after_signing_is_caught(place):
    repository, outbox, put = place
    put(to_bytes(refused_report()))
    path = outbox / "r-20270203-210.json"
    path.write_bytes(path.read_bytes().replace(b"differencing", b"too_many_checks"))
    assert statuses(repository, outbox) == ["not signed by the vault's key"]


def test_text_after_the_signature_is_refused_and_not_copied(place):
    repository, outbox, put = place
    put(to_bytes(refused_report()))
    signature = outbox / "r-20270203-210.json.sig"
    good = signature.read_bytes()
    signature.write_bytes(good + b"93436 0.0123\n")
    assert statuses(repository, outbox) == ["not signed by the vault's key"]
    assert not (repository / "results").exists()
    signature.write_bytes(good)
    assert statuses(repository, outbox) == [COPIED]
    released = repository / "results" / "released" / "toy_momentum" / "checks" / "r-20270203-210.json.sig"
    assert released.read_bytes() == good
    released.write_bytes(good + b"93436 0.0123\n")
    assert len(verify_released(repository)) == 1


@pytest.mark.parametrize("change", [lambda data: data + b" ", lambda data: data.replace(b": ", b":  ", 1), lambda data: data[:-1]])
def test_a_signed_report_in_another_spelling_is_refused(place, change):
    repository, outbox, put = place
    put(change(to_bytes(refused_report())))
    assert statuses(repository, outbox) == ["does not fit the schema"]


def test_another_key_or_no_signature_is_refused(place, tmp_path):
    repository, outbox, put = place
    other, _ = make_key(tmp_path / "elsewhere")
    put(to_bytes(refused_report()), with_key=other)
    assert statuses(repository, outbox) == ["not signed by the vault's key"]
    (outbox / "r-20270203-210.json.sig").unlink()
    assert statuses(repository, outbox) == ["not signed by the vault's key"]


def test_a_signature_does_not_excuse_an_extra_field(place):
    repository, outbox, put = place
    put(json.dumps({**refused_report(), "note": "rows"}, indent=1, sort_keys=True).encode() + b"\n")
    assert statuses(repository, outbox) == ["does not fit the schema"]


def test_a_report_for_an_unknown_case_is_refused(place):
    repository, outbox, put = place
    put(to_bytes({**refused_report(), "paper_id": "no_such_paper"}))
    assert statuses(repository, outbox) == ["no such case in the repository"]


def test_nothing_is_fetched_without_a_public_key(place):
    repository, outbox, put = place
    put(to_bytes(refused_report()))
    (repository / "protocol" / "release_signers").unlink()
    assert statuses(repository, outbox) == ["no public key in protocol/release_signers"]


def test_files_that_do_not_belong_in_the_results_are_reported(place):
    repository, outbox, put = place
    put(to_bytes(refused_report()))
    fetch(outbox, repository)
    folder = repository / "results" / "released" / "toy_momentum"
    (folder / "extra.txt").write_text("x", encoding="utf-8")
    shutil.copy(folder / "checks" / "r-20270203-210.json", folder / "result.json")
    shutil.copy(folder / "checks" / "r-20270203-210.json.sig", folder / "result.json.sig")
    assert verify_released(repository) == [
        "results/released/toy_momentum/result.json: in the wrong place",
        "results/released/toy_momentum/extra.txt: not a report",
    ]


def test_the_commands(place, capsys):
    repository, outbox, put = place
    put(to_bytes(refused_report()))
    assert main(["fetch", str(outbox), "--repository", str(repository)]) == 0
    assert "report 1: copied" in capsys.readouterr().out
    assert main(["verify-released", "--repository", str(repository)]) == 0
    (outbox / "SECRETVALUE.json").write_bytes(b"{}")
    assert main(["fetch", str(outbox), "--repository", str(repository)]) == 1
    assert "SECRETVALUE" not in capsys.readouterr().out
    assert main(["scan", str(outbox)]) == 0


def test_file_names_are_printed_only_when_the_owner_asks(place, capsys):
    """A file name can hold a stock number or a value."""
    repository, _, _ = place
    folder = repository / "results" / "released"
    folder.mkdir(parents=True)
    name = "SECRETVALUE 93436 0.0123.csv.gz"
    (folder / name).write_bytes(b"x")
    relative = f"results/released/{name}"
    mark = hashlib.sha256(relative.encode()).hexdigest()[:8]
    for command, what in ((["scan", str(repository)], "data-file"), (["verify-released", "--repository", str(repository)], "not a report")):
        assert main(command) == 1
        printed = capsys.readouterr()
        assert "SECRETVALUE" not in printed.out + printed.err and "93436" not in printed.out
        assert printed.out.splitlines()[0] == f"1: {what} (1) path {mark}"
        assert main([*command, "--show-names"]) == 1
        assert capsys.readouterr().out.splitlines()[0] == f"1: {what} (1) path {mark} {relative}"


def test_a_report_that_cannot_be_read_does_not_print_its_name(place, monkeypatch, capsys):
    repository, outbox, _ = place
    (outbox / "SECRETVALUE.json").write_bytes(b"{}")

    def locked(path):
        raise PermissionError(13, "in use", str(path))

    monkeypatch.setattr(Path, "read_bytes", locked)
    assert main(["fetch", str(outbox), "--repository", str(repository)]) == 1
    assert "report 1: cannot be read" in capsys.readouterr().out


def test_this_repositorys_results_are_in_order():
    assert verify_released(REPO) == []
