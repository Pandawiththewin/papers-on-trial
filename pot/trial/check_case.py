"""The checks that the files of one case must pass as a set, and the record of a finished case.

Each check is a gate with a name, a status and a reason. Reasons hold names,
line numbers and counts, and what a spec or targets file itself says.
"""

import ast
import hashlib
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import yaml

from pot.battery.lint import LintReport, lint_source
from pot.battery.run import BatteryReport
from pot.market.battery import lint_market_source
from pot.market.spec import MarketSpec, load_market_spec
from pot.trial.case_tests import run_case_tests
from pot.trial.kept import DECISIONS, KEPT_FROM_CODER, TARGETS, lines_that_name_kept_files
from pot.trial.kind import MARKET, case_kind
from pot.trial.paper import PAPER, load_paper
from pot.trial.spec import NO_PAPER, CaseSpec, SpecError, load_spec
from pot.trial.targets import load_targets

PASS, FAIL, NOT_RUN = "PASS", "FAIL", "not run"
SPEC, CODE, FROZEN = "spec.yaml", "signal.py", "frozen.yaml"
HEADINGS = ("Engine gaps", "Data needed")
FROZEN_FILES = (CODE, SPEC, TARGETS)  # and paper.yaml, in a case that has one
FROZEN_NOTE = "# Written by python -m pot freeze-case: the SHA-256 of each file. check-case compares them. Do not edit.\n"
NO_CODE = "no signal.py yet"

Battery = Callable[[Path], BatteryReport]


@dataclass(frozen=True)
class Gate:
    name: str
    status: str
    reason: str

    def line(self) -> str:
        return f"{self.name}: {self.status} ({self.reason})"


@dataclass(frozen=True)
class CaseCheck:
    gates: tuple[Gate, ...]
    has_code: bool

    @property
    def passed(self) -> bool:
        """True when no gate failed. A gate that was not run does not count against the case."""
        return all(gate.status != FAIL for gate in self.gates)


class FreezeError(ValueError):
    """The case cannot be frozen. check holds the gates, if they were run."""

    def __init__(self, message: str, check: CaseCheck | None = None):
        super().__init__(message)
        self.check = check


def load_case_spec(case_dir) -> CaseSpec | MarketSpec:
    """The spec of a stock or a market case, whichever it is."""
    loader = load_market_spec if case_kind(case_dir) == MARKET else load_spec
    return loader(Path(case_dir) / SPEC)


def file_problem(error: Exception, file: str) -> str:
    """What went wrong while reading a file. The text of an unexpected error is withheld: it could quote anything."""
    if isinstance(error, SpecError):
        return str(error)
    if isinstance(error, FileNotFoundError):
        return f"{file} is missing"
    if isinstance(error, yaml.MarkedYAMLError) and error.problem_mark is not None:
        return f"not valid YAML at line {error.problem_mark.line + 1}"
    return f"stopped by {type(error).__name__}"


def _spec_gate(case: Path) -> tuple[Gate, CaseSpec | MarketSpec | None]:
    try:
        spec = load_case_spec(case)
    except Exception as error:
        return Gate(SPEC, FAIL, file_problem(error, SPEC)), None
    return Gate(SPEC, PASS, f"{len(spec.rules)} rules, {len(spec.ambiguities)} open points"), spec


def _targets_gate(case: Path, spec) -> Gate:
    if not (case / TARGETS).is_file():
        return Gate(TARGETS, FAIL, f"{TARGETS} is missing")
    if spec is None:
        return Gate(TARGETS, NOT_RUN, f"{SPEC} does not load")
    try:
        targets = load_targets(case / TARGETS, spec.paper_id)
    except Exception as error:
        return Gate(TARGETS, FAIL, file_problem(error, TARGETS))
    return Gate(TARGETS, PASS, f"{len(targets.claims)} claims, primary {targets.primary.id}")


def _copy_on_disk(case: Path, paper_id: str, recorded: str) -> tuple[bool, str]:
    """Whether the paper's file on this computer is the recorded one, and what to say about it.

    Copies are never committed, so most computers have none, and that is no failure.
    """
    copy = case.resolve().parent.parent / "papers" / paper_id / "paper.pdf"
    if not copy.is_file():
        return True, "copy not on this computer"
    if hashlib.sha256(copy.read_bytes()).hexdigest() != recorded.lower():
        return False, "the SHA-256 of papers/.../paper.pdf is not the recorded one"
    return True, "the copy has the recorded SHA-256"


def _version_read(case: Path, paper_id: str) -> str | None:
    """The version targets.yaml was read from. None when there is no such file, or one that its own gate refuses."""
    try:
        return load_targets(case / TARGETS, paper_id).version_read
    except Exception:
        return None


def _paper_gate(case: Path, spec, code_only: bool) -> Gate:
    if spec is None:
        return Gate(PAPER, NOT_RUN, f"{SPEC} does not load")
    if not (case / PAPER).is_file():
        if all(rule["source"].startswith(NO_PAPER) for rule in spec.rules):
            return Gate(PAPER, NOT_RUN, "a made-up case has no paper")
        return Gate(PAPER, FAIL, f"{PAPER} is missing, and the rules cite pages")
    try:
        copy = load_paper(case / PAPER, spec.paper_id).copy
        good, words = _copy_on_disk(case, spec.paper_id, copy.sha256)
    except Exception as error:
        return Gate(PAPER, FAIL, file_problem(error, PAPER))
    read = None if code_only else _version_read(case, spec.paper_id)
    if read not in (None, copy.version):
        return Gate(PAPER, FAIL, f'the copy is "{copy.version}", but {TARGETS} was read from "{read}"')
    return Gate(PAPER, PASS, f"{copy.version}, {words}") if good else Gate(PAPER, FAIL, words)


def _has_heading(text: str, heading: str) -> bool:
    return re.search(rf"^#{{1,6}}[ \t]+{heading}:?[ \t]*#*[ \t]*$", text, re.MULTILINE | re.IGNORECASE) is not None


def _decisions_gate(case: Path) -> Gate:
    try:
        text = (case / DECISIONS).read_text(encoding="utf-8")
    except Exception as error:
        return Gate(DECISIONS, FAIL, file_problem(error, DECISIONS))
    absent = [f'"{heading}"' for heading in HEADINGS if not _has_heading(text, heading)]
    if absent:
        return Gate(DECISIONS, FAIL, "no heading " + " and no heading ".join(absent))
    return Gate(DECISIONS, PASS, "both headings are there")


def _kept_gates(case: Path) -> list[Gate]:
    """In the coder's checkout: none of the files that hold what the paper found may be there."""
    return [
        Gate(name, FAIL, "it is here, and it is kept from the coder: stop and say so")
        if (case / name).exists()
        else Gate(name, NOT_RUN, "kept from the coder")
        for name in KEPT_FROM_CODER
    ]


def _code_gate(source: str, market: bool) -> Gate:
    report: LintReport = lint_market_source(source) if market else lint_source(source)
    if not report.passed:
        return Gate(CODE, FAIL, ", ".join(finding.text() for finding in report.findings))
    wanted = "compute_weights" if market else "compute_signal"
    if wanted not in {part.name for part in ast.parse(source).body if isinstance(part, ast.FunctionDef)}:
        return Gate(CODE, FAIL, f"no function {wanted}")
    return Gate(CODE, PASS, "no lint findings")


def _names_gate(source: str) -> Gate:
    """The code may not reach for the paper's own numbers. Comments may say what they like."""
    name = "targets not named"
    try:
        lines = lines_that_name_kept_files(source)
    except SyntaxError:
        return Gate(name, NOT_RUN, f"{CODE} is not valid Python")
    if lines:
        return Gate(name, FAIL, f"a file kept from the coder is named at line {', '.join(map(str, lines))}")
    return Gate(name, PASS, "the code never names them")


def _battery_gate(case: Path, battery: Battery | None, runnable: bool) -> Gate:
    name = "look-ahead battery"
    if battery is None:
        return Gate(name, NOT_RUN, "left out by --quick")
    if not runnable:
        return Gate(name, NOT_RUN, "the case fails a check above")
    try:
        report = battery(case)
    except Exception as error:
        return Gate(name, FAIL, f"stopped by {type(error).__name__}")
    if report.passed:
        return Gate(name, PASS, f"{len(report.checks)} checks passed")
    return Gate(name, FAIL, "; ".join(check.line() for check in report.checks if check.status == "FAIL"))


def _case_tests_gate(case: Path, quick: bool, runnable: bool) -> Gate:
    name = "case tests"
    if quick:
        return Gate(name, NOT_RUN, "left out by --quick")
    if not runnable:
        return Gate(name, NOT_RUN, "the case fails a check above")
    try:
        report = run_case_tests(case)
    except Exception as error:
        return Gate(name, FAIL, f"stopped by {type(error).__name__}")
    if report is None:
        return Gate(name, NOT_RUN, "the case has no test files")
    return Gate(name, PASS if report.passed else FAIL, report.reason)


def _code_gates(case: Path, spec, battery: Battery | None) -> list[Gate]:
    if not (case / CODE).is_file():
        return [Gate(name, NOT_RUN, NO_CODE) for name in (CODE, "targets not named", "look-ahead battery", "case tests")]
    try:
        source = (case / CODE).read_text(encoding="utf-8")
        market = isinstance(spec, MarketSpec)
        code = Gate(CODE, NOT_RUN, f"{SPEC} does not load") if spec is None else _code_gate(source, market)
        names = _names_gate(source)
    except Exception as error:
        code, names, source = Gate(CODE, FAIL, file_problem(error, CODE)), Gate("targets not named", NOT_RUN, "unreadable"), None
    runnable = code.status == names.status == PASS
    return [code, names, _battery_gate(case, battery, runnable), _case_tests_gate(case, battery is None, runnable)]


def file_hash(path) -> str:
    """The SHA-256 of a text file as git stores it, with plain line ends."""
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _frozen_gate(case: Path, code_only: bool) -> Gate:
    name = "frozen files"
    if not (case / FROZEN).is_file():
        return Gate(name, NOT_RUN, "not frozen yet")
    try:
        record = yaml.safe_load((case / FROZEN).read_text(encoding="utf-8"))
    except Exception as error:
        return Gate(name, FAIL, f"{FROZEN}: {file_problem(error, FROZEN)}")
    if not isinstance(record, dict) or set(record) - {PAPER} != set(FROZEN_FILES):
        return Gate(name, FAIL, f"{FROZEN} must name {', '.join(FROZEN_FILES)} and, if there is one, {PAPER}")
    problems = [f"{PAPER} is not in {FROZEN}"] if PAPER not in record and (case / PAPER).is_file() else []
    compared = [file for file in record if not (code_only and file in KEPT_FROM_CODER)]
    for file in compared:
        if not (case / file).is_file():
            problems.append(f"{file} is missing")
        elif file_hash(case / file) != record[file]:
            problems.append(f"{file} changed since the freeze")
    if problems:
        return Gate(name, FAIL, ", ".join(problems))
    return Gate(name, PASS, f"{len(compared)} files unchanged since the freeze")


def check_case(case_dir, battery: Battery | None, code_only: bool = False) -> CaseCheck:
    """Run every gate on one case. battery: runs the look-ahead battery on a case folder.

    None leaves out the slow gates, the battery and the case's own tests. Both
    run the case's code, so they are left out as well when a check that only
    reads the code has failed.

    code_only: the case is in the coder's checkout, so the files that hold what
    the paper found must be absent, and that they are is checked instead.
    """
    case = Path(case_dir)
    spec_gate, spec = _spec_gate(case)
    kept = _kept_gates(case) if code_only else [_targets_gate(case, spec), _decisions_gate(case)]
    gates = [spec_gate, _paper_gate(case, spec, code_only), *kept, *_code_gates(case, spec, battery), _frozen_gate(case, code_only)]
    return CaseCheck(tuple(gates), has_code=(case / CODE).is_file())


def freeze_case(case_dir, battery: Battery) -> CaseCheck:
    """Write frozen.yaml, the hashes of the spec, the code, the targets and the paper's record, for a case that passes every gate.

    The hashes are taken before the checks, so a file that changes meanwhile no longer matches.
    """
    case = Path(case_dir)
    if (case / FROZEN).exists():
        raise FreezeError("the case is already frozen")
    hashes = {file: file_hash(case / file) for file in (*FROZEN_FILES, PAPER) if (case / file).is_file()}
    check = check_case(case, battery)
    if not check.passed:
        raise FreezeError("the case fails a check", check)
    if not check.has_code:
        raise FreezeError("there is no signal.py yet", check)
    with (case / FROZEN).open("x", encoding="utf-8", newline="\n") as file:
        file.write(FROZEN_NOTE + yaml.safe_dump(hashes))
    return check
