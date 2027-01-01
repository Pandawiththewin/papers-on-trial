"""check-case --code-only: the checks in the coder's checkout, which must not hold what the paper found."""

import shutil
from pathlib import Path

import pytest

from pot import cli
from pot.battery.run import BatteryReport, CheckResult
from pot.cli import main
from pot.trial import check_case as checks

KEPT = ["targets.yaml", "decisions.md", "agreement.yaml", "readings"]


@pytest.fixture
def case(tmp_path):
    """A toy case as the coder has it."""
    folder = Path(shutil.copytree("cases/toy_momentum", tmp_path / "case"))
    for name in ("targets.yaml", "decisions.md"):
        (folder / name).unlink()
    return folder


def run(capsys, command, case, *flags):
    code = main([command, str(case), *flags])
    return code, capsys.readouterr().out.splitlines()


def test_the_kept_files_are_not_missed(capsys, case):
    code, lines = run(capsys, "check-case", case, "--code-only", "--quick")
    assert code == 0 and lines[-1] == "check-case: pass (code only)"
    for name in KEPT:
        assert f"{name}: not run (kept from the coder)" in lines
    assert "signal.py: PASS (no lint findings)" in lines
    assert run(capsys, "check-case", case, "--quick")[0] == 1


@pytest.mark.parametrize("name", KEPT)
def test_a_kept_file_that_is_there_fails(capsys, case, name):
    if name == "readings":
        (case / name).mkdir()
    else:
        (case / name).write_text("", encoding="utf-8")
    code, lines = run(capsys, "check-case", case, "--code-only", "--quick")
    assert code == 1 and lines[-1] == "check-case: FAIL (code only)"
    assert [line for line in lines if "FAIL" in line][:-1] == [f"{name}: FAIL (it is here, and it is kept from the coder: stop and say so)"]


def test_a_complete_case_fails_in_this_mode(capsys):
    assert run(capsys, "check-case", "cases/toy_momentum", "--code-only", "--quick")[0] == 1


def test_everything_else_is_still_checked(capsys, case):
    with (case / "signal.py").open("a", encoding="utf-8") as file:
        file.write("\nimport os\n")
    code, lines = run(capsys, "check-case", case, "--code-only", "--quick")
    assert code == 1 and any(line.startswith("signal.py: FAIL (import") for line in lines)
    shutil.copy("cases/toy_momentum/signal.py", case)
    (case / "spec.yaml").write_text("kind: stock\n", encoding="utf-8")
    assert run(capsys, "check-case", case, "--code-only", "--quick")[0] == 1


@pytest.mark.parametrize("status, code", [("pass", 0), ("FAIL", 1)])
def test_the_battery_runs_in_this_mode(capsys, case, monkeypatch, status, code):
    monkeypatch.setattr(cli, "_battery_report", lambda case_dir: BatteryReport((CheckResult("poison", status),)))
    assert run(capsys, "check-case", case, "--code-only")[0] == code


def test_before_there_is_code(capsys, case):
    (case / "signal.py").unlink()
    code, lines = run(capsys, "check-case", case, "--code-only")
    assert code == 0 and lines[-1] == "check-case: pass (code only, rules only)"


def test_a_frozen_case_is_compared_without_its_targets(capsys, tmp_path, case):
    whole = Path(shutil.copytree("cases/toy_momentum", tmp_path / "whole"))
    checks.freeze_case(whole, lambda case_dir: BatteryReport(()))
    shutil.copy(whole / "frozen.yaml", case)
    code, lines = run(capsys, "check-case", case, "--code-only", "--quick")
    assert code == 0 and "frozen files: PASS (2 files unchanged since the freeze)" in lines
    with (case / "signal.py").open("a", encoding="utf-8") as file:
        file.write("# changed\n")
    code, lines = run(capsys, "check-case", case, "--code-only", "--quick")
    assert code == 1 and "frozen files: FAIL (signal.py changed since the freeze)" in lines


def test_a_case_is_never_frozen_in_this_mode(capsys, case):
    with pytest.raises(SystemExit) as stop:
        main(["freeze-case", str(case), "--code-only"])
    assert stop.value.code == 2
    capsys.readouterr()
    assert run(capsys, "freeze-case", case)[0] == 1
    assert not (case / "frozen.yaml").exists()
