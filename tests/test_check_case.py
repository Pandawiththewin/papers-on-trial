"""The commands check-case and freeze-case."""

import hashlib
import shutil
from functools import partial
from pathlib import Path

import pytest
import yaml

from pot import cli
from pot.battery.planted import PLANTED, write_case
from pot.battery.run import BatteryReport, CheckResult
from pot.cli import main
from pot.synth.world import make_world
from pot.trial import check_case as checks

TOYS = sorted(path.as_posix() for path in Path("cases").glob("toy_*"))
STOCK, MARKET = "cases/toy_momentum", "cases/toy_trend"
GATES = ["spec.yaml", "paper.yaml", "targets.yaml", "decisions.md", "signal.py", "targets not named", "look-ahead battery", "case tests", "frozen files"]


@pytest.fixture(params=[STOCK, MARKET])
def case(request, tmp_path):
    return Path(shutil.copytree(request.param, tmp_path / "case"))


def run(capsys, *args):
    code = main([str(arg) for arg in args])
    return code, capsys.readouterr().out.splitlines()


def quick(capsys, case):
    """The exit code, and the status and reason of every gate."""
    code, lines = run(capsys, "check-case", case, "--quick")
    gates = {}
    for line in lines[1:-1]:
        name, rest = line.split(": ", 1)
        status = next(word for word in ("PASS", "FAIL", "not run") if rest.startswith(word))
        gates[name] = (status, rest.removeprefix(status).strip(" ()"))
    assert list(gates) == GATES
    assert lines[-1].startswith("check-case: pass" if code == 0 else "check-case: FAIL")
    assert code == int(any(status == "FAIL" for status, _ in gates.values()))
    return code, gates


def failed(gates):
    return [name for name, (status, _) in gates.items() if status == "FAIL"]


def edit(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8", newline="\n")


def test_there_are_seven_toy_cases():
    assert len(TOYS) == 7


@pytest.mark.parametrize("toy", TOYS)
def test_every_toy_case_passes(capsys, toy):
    code, gates = quick(capsys, toy)
    assert code == 0
    assert {name for name in GATES if gates[name][0] == "not run"} == {"paper.yaml", "look-ahead battery", "case tests", "frozen files"}
    assert "--quick" in gates["look-ahead battery"][1]


@pytest.mark.parametrize("toy", TOYS)
def test_the_toy_files_say_that_they_are_made_up(toy):
    for name in ("targets.yaml", "decisions.md"):
        assert "made up" in (Path(toy) / name).read_text(encoding="utf-8").lower()


@pytest.mark.parametrize("toy", [STOCK, MARKET])
def test_a_toy_case_passes_in_full(capsys, toy):
    code, lines = run(capsys, "check-case", toy)
    assert code == 0
    assert "look-ahead battery: PASS (5 checks passed)" in lines
    assert lines[-1] == "check-case: pass"


def test_the_spec_must_load(capsys, case):
    edit(case / "spec.yaml", "id: R2", "id: R1")
    code, gates = quick(capsys, case)
    assert failed(gates) == ["spec.yaml"] and "R1 is there twice" in gates["spec.yaml"][1]
    assert gates["targets.yaml"][0] == "not run"


@pytest.mark.parametrize("name", ["spec.yaml", "targets.yaml", "decisions.md"])
def test_a_missing_file_is_named(capsys, case, name):
    (case / name).unlink()
    _, gates = quick(capsys, case)
    assert failed(gates) == [name] and "missing" in gates[name][1]


@pytest.mark.parametrize("name", ["spec.yaml", "targets.yaml"])
def test_a_file_that_is_no_yaml_fails_with_its_line(capsys, case, name):
    (case / name).write_text("a: 1\nb: [1\nc: 2\n", encoding="utf-8")
    _, gates = quick(capsys, case)
    assert failed(gates) == [name] and "line 3" in gates[name][1]


def test_an_unexpected_error_is_a_failure_too(capsys, case):
    edit(case / "spec.yaml", "publication_year: 1976", "publication_year: null")
    _, gates = quick(capsys, case)
    assert failed(gates) == ["spec.yaml"] and "TypeError" in gates["spec.yaml"][1]


def test_the_targets_must_belong_to_the_spec(capsys, case):
    edit(case / "targets.yaml", "paper_id: toy_", "paper_id: other_")
    _, gates = quick(capsys, case)
    assert failed(gates) == ["targets.yaml"] and "paper_id" in gates["targets.yaml"][1]


@pytest.mark.parametrize("heading", ["Engine gaps", "Data needed"])
@pytest.mark.parametrize("instead", ["", "{}", "**{}**", "## {} and more", "    ## {}"])
def test_the_decisions_need_both_headings(capsys, case, heading, instead):
    edit(case / "decisions.md", f"## {heading}", instead.format(heading))
    _, gates = quick(capsys, case)
    assert failed(gates) == ["decisions.md"] and heading in gates["decisions.md"][1]


@pytest.mark.parametrize("line", ["# {}", "### {}:", "## {} ##"])
def test_headings_of_any_level(capsys, case, line):
    edit(case / "decisions.md", "## Engine gaps", line.format("Engine gaps"))
    assert quick(capsys, case)[0] == 0


def test_a_case_without_code_is_rules_only(capsys, case):
    (case / "signal.py").unlink()
    code, lines = run(capsys, "check-case", case)
    assert code == 0
    assert "rules only" in lines[0] and lines[-1] == "check-case: pass (rules only)"
    _, gates = quick(capsys, case)
    assert all(gates[name] == ("not run", "no signal.py yet") for name in ("signal.py", "targets not named", "look-ahead battery", "case tests"))
    edit(case / "spec.yaml", "id: R2", "id: R1")
    assert quick(capsys, case)[0] == 1


def test_the_lint_finding_is_shown(capsys, case):
    with (case / "signal.py").open("a", encoding="utf-8") as file:
        file.write("\n\ndef helper(x):\n    return x.shift(-1)\n")
    _, gates = quick(capsys, case)
    assert failed(gates) == ["signal.py"] and "negative-shift at line" in gates["signal.py"][1]


def test_each_kind_has_its_own_lint(capsys, tmp_path):
    """A market case may work across columns and import its own helpers; a stock case may do neither."""
    for toy, passes in ((STOCK, False), (MARKET, True)):
        case = shutil.copytree(toy, tmp_path / Path(toy).name)
        name = "compute_weights" if passes else "compute_signal"
        source = f"from pot.market.api import day_of_week\n\n\ndef {name}(data):\n    return data.wide('a').sum(axis=1)\n"
        (case / "signal.py").write_text(source, encoding="utf-8")
        assert quick(capsys, case)[0] == (0 if passes else 1)


def test_the_function_must_have_the_name_for_its_kind(capsys, case):
    source = (case / "signal.py").read_text(encoding="utf-8")
    wanted = "compute_signal" if "compute_signal" in source else "compute_weights"
    edit(case / "signal.py", f"def {wanted}(", "def compute(")
    _, gates = quick(capsys, case)
    assert failed(gates) == ["signal.py"] and wanted in gates["signal.py"][1]


@pytest.mark.parametrize(
    "line",
    [
        'x = "cases/a/targets.yaml"',
        'x = "Decisions.MD"',
        'x = f"{1}/agreement.yaml"',
        'x = b"targets.yaml"',
        'x = "readings"',
        'x = "cases/a/readings/b"',
        'x = "readings\\\\a"',
        "x = [load_targets]",
        "x = a.load_targets",
        "from pot.trial.targets import load_targets as x",
    ],
)
def test_the_code_may_not_name_what_is_kept_from_the_coder(capsys, case, line):
    source = (case / "signal.py").read_text(encoding="utf-8")
    (case / "signal.py").write_text(source + line + "\n", encoding="utf-8")
    _, gates = quick(capsys, case)
    assert "targets not named" in failed(gates)
    assert f"line {len(source.splitlines()) + 1}" in gates["targets not named"][1]


@pytest.mark.parametrize(
    "line",
    [
        "# the paper targets a volatility; see targets.yaml, decisions.md and readings/a",
        "TARGETS = 1",
        'X = "the target"',
        'X = "two readings of the rule"',
        'X = "my_targets_yaml"',
    ],
)
def test_ordinary_words_and_comments_do_not_count(capsys, case, line):
    with (case / "signal.py").open("a", encoding="utf-8") as file:
        file.write(line + "\n")
    code, gates = quick(capsys, case)
    assert code == 0 and gates["targets not named"][0] == "PASS"


def test_code_that_is_no_python_fails_once(capsys, case):
    (case / "signal.py").write_text("def compute(:\n", encoding="utf-8")
    _, gates = quick(capsys, case)
    assert failed(gates) == ["signal.py"] and gates["targets not named"] == ("not run", "signal.py is not valid Python")


def test_the_battery_decides_when_it_is_run(capsys, tmp_path, monkeypatch):
    """The planted bug of this test is one the lint does not see."""
    monkeypatch.setattr(cli, "make_world", partial(make_world, n_stocks=60, n_months=72))
    bug = "def compute_signal(data):\n    x = data.wide('mthret')\n    return x - x.mean()\n"
    case = write_case(bug, STOCK, tmp_path)
    for name in ("targets.yaml", "decisions.md"):
        shutil.copy(Path(STOCK) / name, case / name)
    assert quick(capsys, case)[0] == 0
    code, lines = run(capsys, "check-case", case)
    assert code == 1 and lines[-1] == "check-case: FAIL"
    (line,) = [line for line in lines if line.startswith("look-ahead battery")]
    assert "FAIL" in line and "truncation: FAIL" in line and "lint" not in line


def never(case_dir):
    raise AssertionError("the battery must not run")


@pytest.mark.parametrize("extra", ["\n\nimport os\n", "\nX = 'targets.yaml'\n"])
def test_code_that_fails_a_reading_check_is_not_run(case, extra):
    with (case / "signal.py").open("a", encoding="utf-8") as file:
        file.write(extra)
    result = checks.check_case(case, never)
    (gate,) = [gate for gate in result.gates if gate.name == "look-ahead battery"]
    assert gate.status == "not run" and not result.passed


def test_a_battery_that_stops_is_a_failure(case):
    def stops(case_dir):
        raise KeyError("a value")

    result = checks.check_case(case, stops)
    (gate,) = [gate for gate in result.gates if gate.name == "look-ahead battery"]
    assert gate.status == "FAIL" and "KeyError" in gate.reason and "a value" not in gate.reason


# Freezing


def passes(case_dir):
    return BatteryReport((CheckResult("lint", "pass"),))


def fails(case_dir):
    return BatteryReport((CheckResult("lint", "pass"), CheckResult("poison", "FAIL", "1 of 2")))


def test_freezing_writes_the_hashes(case):
    checks.freeze_case(case, passes)
    names = ["signal.py", "spec.yaml", "targets.yaml"]
    frozen = yaml.safe_load((case / "frozen.yaml").read_text(encoding="utf-8"))
    assert frozen == {name: hashlib.sha256((case / name).read_bytes()).hexdigest() for name in names}


def test_the_command_freezes_after_the_full_check(capsys, tmp_path):
    case = shutil.copytree(MARKET, tmp_path / "case")
    code, lines = run(capsys, "freeze-case", case)
    assert code == 0
    assert "look-ahead battery: PASS (5 checks passed)" in lines and lines[-1] == "freeze-case: wrote frozen.yaml"
    code, gates = quick(capsys, case)
    assert code == 0 and gates["frozen files"] == ("PASS", "3 files unchanged since the freeze")
    before = (case / "frozen.yaml").read_bytes()
    code, lines = run(capsys, "freeze-case", case)
    assert code == 1 and lines == ["freeze-case: refused, the case is already frozen"]
    assert (case / "frozen.yaml").read_bytes() == before


def test_a_case_that_fails_is_not_frozen(capsys, case, monkeypatch):
    monkeypatch.setattr(cli, "_battery_report", fails)
    code, lines = run(capsys, "freeze-case", case)
    assert code == 1 and lines[-1] == "freeze-case: refused, the case fails a check"
    assert "look-ahead battery: FAIL (poison: FAIL (1 of 2))" in lines
    assert not (case / "frozen.yaml").exists()


def test_a_case_without_code_is_not_frozen(capsys, case):
    (case / "signal.py").unlink()
    code, lines = run(capsys, "freeze-case", case)
    assert code == 1 and lines[-1] == "freeze-case: refused, there is no signal.py yet"
    assert not (case / "frozen.yaml").exists()


@pytest.mark.parametrize("name", ["signal.py", "spec.yaml", "targets.yaml"])
def test_a_change_after_the_freeze_is_named(capsys, case, name):
    checks.freeze_case(case, passes)
    with (case / name).open("a", encoding="utf-8") as file:
        file.write("# a comment\n")
    _, gates = quick(capsys, case)
    assert failed(gates) == ["frozen files"]
    assert gates["frozen files"][1] == f"{name} changed since the freeze"


def test_removed_code_after_the_freeze_is_a_failure(capsys, case):
    checks.freeze_case(case, passes)
    (case / "signal.py").unlink()
    code, gates = quick(capsys, case)
    assert code == 1 and gates["frozen files"] == ("FAIL", "signal.py is missing")


def test_decisions_may_grow_after_the_freeze(capsys, case):
    checks.freeze_case(case, passes)
    with (case / "decisions.md").open("a", encoding="utf-8") as file:
        file.write("One more remark.\n")
    assert quick(capsys, case)[0] == 0


def test_line_ends_do_not_matter(capsys, case):
    """Git may write a file with Windows line ends; the text is the same."""
    checks.freeze_case(case, passes)
    path = case / "spec.yaml"
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    assert quick(capsys, case)[0] == 0


@pytest.mark.parametrize("text", ["", "just words", "signal.py: abc\n", "a: [1\n"])
def test_a_damaged_record_is_a_failure(capsys, case, text):
    (case / "frozen.yaml").write_text(text, encoding="utf-8")
    _, gates = quick(capsys, case)
    assert failed(gates) == ["frozen files"] and "frozen.yaml" in gates["frozen files"][1]


def test_a_file_changed_during_the_check_is_caught_later(capsys, case):
    def changes_the_code(case_dir):
        with (case / "signal.py").open("a", encoding="utf-8") as file:
            file.write("# changed\n")
        return passes(case_dir)

    checks.freeze_case(case, changes_the_code)
    assert failed(quick(capsys, case)[1]) == ["frozen files"]
