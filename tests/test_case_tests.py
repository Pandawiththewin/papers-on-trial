"""The tests that live in a case's folder: run together by pytest, and one case at a time by check-case."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from pot.battery.run import BatteryReport, CheckResult
from pot.cli import main
from pot.trial import check_case as checks

ROOT = Path(__file__).resolve().parents[1]
GOOD = """\
from pathlib import Path

from pot.synth.small_panel import small_panel
from pot.trial.runner import case_signal

CASE = Path(__file__).parent


def test_R1_eleven_months_of_two_percent():
    panel = small_panel([(10001, 197001 + month, 0.02) for month in range(12)])
    assert abs(case_signal(CASE, panel).loc[197012, 10001] - (1.02**11 - 1)) < 1e-12


def test_R1_too_short_a_history_gives_nothing():
    panel = small_panel([(10001, 197001 + month, 0.02) for month in range(11)])
    assert case_signal(CASE, panel)[10001].isna().all()
"""
BAD = "def test_R2_fine():\n    pass\n\n\ndef test_R2_wrong():\n    assert 1 == 2, 'a value'\n\n\ndef test_R2_also_wrong():\n    assert 0\n"
SKIPS = "import pytest\n\n\ndef test_later():\n    pytest.skip('not yet')\n"


@pytest.fixture
def case(tmp_path):
    return Path(shutil.copytree("cases/toy_momentum", tmp_path / "cases" / "made_up"))


def write(case, **files):
    for name, text in files.items():
        (case / f"{name}.py").write_text(text, encoding="utf-8")


def passes(case_dir):
    return BatteryReport((CheckResult("lint", "pass"),))


def gate(case, battery=passes, **settings):
    (found,) = [gate for gate in checks.check_case(case, battery, **settings).gates if gate.name == "case tests"]
    return found.status, found.reason


def test_tests_that_pass_are_counted(case):
    write(case, test_signal=GOOD, test_breaker=GOOD)
    assert gate(case) == ("PASS", "4 passed")


def test_the_first_failure_is_named(case):
    write(case, test_signal=GOOD, test_breaker=BAD)
    assert gate(case) == ("FAIL", "2 of 5 failed, the first is test_breaker.py: test_R2_wrong")


def test_a_failing_test_fails_the_command(capsys, case, monkeypatch):
    from pot import cli

    monkeypatch.setattr(cli, "_battery_report", passes)
    write(case, test_signal=BAD)
    assert main(["check-case", str(case)]) == 1
    assert "case tests: FAIL (2 of 3 failed, the first is test_signal.py: test_R2_wrong)" in capsys.readouterr().out.splitlines()
    write(case, test_signal=GOOD)
    assert main(["check-case", str(case)]) == 0


def test_a_case_without_tests(case):
    assert gate(case) == ("not run", "the case has no test files")


def test_a_file_that_cannot_be_read_by_pytest_fails(case):
    write(case, test_signal=GOOD, test_breaker="import no_such_module\n")
    assert gate(case) == ("FAIL", "pytest could not load test_breaker.py")


@pytest.mark.parametrize("text", ["X = 1\n", SKIPS])
def test_files_in_which_no_test_ran_fail(case, text):
    write(case, test_signal=text)
    status, reason = gate(case)
    assert status == "FAIL" and "no test" in reason


def test_skipped_tests_are_told(case):
    write(case, test_signal=GOOD, test_breaker=SKIPS)
    assert gate(case) == ("PASS", "2 passed, 1 skipped")


def test_quick_leaves_them_out(capsys, case):
    write(case, test_signal=BAD)
    assert main(["check-case", str(case), "--quick"]) == 0
    assert "case tests: not run (left out by --quick)" in capsys.readouterr().out.splitlines()


@pytest.mark.parametrize("text, status", [(GOOD, "PASS"), (BAD, "FAIL")])
def test_they_run_in_the_coders_checkout_too(case, text, status):
    for name in ("targets.yaml", "decisions.md"):
        (case / name).unlink()
    write(case, test_signal=text)
    assert gate(case, code_only=True)[0] == status


def test_they_are_not_run_when_the_code_fails_the_lint(case):
    write(case, test_signal=GOOD)
    with (case / "signal.py").open("a", encoding="utf-8") as file:
        file.write("\nimport os\n")
    assert gate(case) == ("not run", "the case fails a check above")


def test_a_failing_test_stops_the_freeze(case):
    write(case, test_signal=BAD)
    with pytest.raises(checks.FreezeError, match="fails a check"):
        checks.freeze_case(case, passes)


def test_the_settings_of_an_outer_run_do_not_reach_them(case, monkeypatch):
    monkeypatch.setenv("PYTEST_ADDOPTS", "--collect-only")
    write(case, test_signal=GOOD)
    assert gate(case) == ("PASS", "2 passed")


def test_they_run_against_this_engine_and_leave_nothing_behind(case, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("PYTHONDONTWRITEBYTECODE", raising=False)
    write(case, test_signal=f"import pot\n\n\ndef test_where():\n    assert pot.__file__.startswith({str(ROOT)!r})\n")
    before = sorted(path.name for path in case.rglob("*"))
    assert gate(case) == ("PASS", "1 passed")
    assert sorted(path.name for path in case.rglob("*")) == before


def test_many_cases_with_files_of_the_same_name_run_together(case):
    """As python -m pytest cases does, with the settings of this repository."""
    other = Path(shutil.copytree(case, case.parent / "another"))
    for folder in (case, other):
        write(folder, test_signal=GOOD, test_breaker=GOOD)
    command = [sys.executable, "-m", "pytest", "-c", str(ROOT / "pyproject.toml"), "-p", "no:cacheprovider", str(case.parent)]
    done = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout
    assert done.stdout.count(".") >= 8
