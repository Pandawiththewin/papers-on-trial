"""Outside the vault: check reports in the outbox and copy good ones into results/released/. Read them there."""

import math
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from pot.stats.params import VerdictParams, load_params
from pot.trial.spec import SpecError, load_spec
from pot.vault.dates import hide_time
from pot.vault.release import GateError, recheck
from pot.vault.report import MAX_BYTES, RELEASED, SEALED, ReportError, block_months, from_bytes
from pot.vault.rules import ReleaseRules, load_rules
from pot.vault.sign import signature_path, verify_bytes

SIGNERS = Path("protocol") / "release_signers"
RELEASED_FOLDER = Path("results") / "released"
COPIED, ALREADY_THERE = "copied", "already there"


def monthly_returns(report: dict, scale: float = 1.0) -> pd.DataFrame:
    """The months of a fetched sealed report as the judge takes them (pot.trial.judge): yyyymm and ret_ls, after costs.

    A month's cost is defined as its block's total divided by the block's months: when in the block the
    costs arose is not known outside the vault. scale multiplies the costs; 0 gives the returns before costs.
    """
    if (report["status"], report["mode"]) != (RELEASED, SEALED):
        raise ValueError("only a released sealed report holds monthly returns")
    if not 0.0 <= scale < math.inf:
        raise ValueError("scale must be finite and not negative")
    cost = {month: block["cost"] / block["months"]
            for block, months in zip(report["costs"]["blocks"], block_months(report)) for month in months}  # fmt: skip
    rows = [(row["month"], row["ret"] - scale * cost[row["month"]]) for row in report["series"]]
    return pd.DataFrame(rows, columns=["yyyymm", "ret_ls"])


@dataclass(frozen=True)
class Outcome:
    number: int  # position in the outbox: an unchecked file's name is not repeated, it could carry data
    status: str
    path: str = ""  # where a good report went, relative to the repository

    @property
    def good(self) -> bool:
        return self.status in (COPIED, ALREADY_THERE)


def check_report_file(path: Path, repository: Path, rules: ReleaseRules, params: VerdictParams):
    """(report, bytes) of a file that passes every check, or a fixed phrase saying which check failed."""
    signers = repository / SIGNERS
    if not signers.is_file():
        return "no public key in protocol/release_signers"
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        return "too large"
    try:
        data = path.read_bytes()
    except OSError:
        return "cannot be read"
    signature = signature_path(path)
    if not signature.is_file() or not verify_bytes(data, signature, signers):
        return "not signed by the vault's key"
    try:
        report = from_bytes(data)
    except ReportError:
        return "does not fit the schema"
    try:
        recheck(report, load_spec(repository / "cases" / report["paper_id"] / "spec.yaml"), rules, params)
    except OSError:
        return "no such case in the repository"
    except (GateError, SpecError):
        return "does not match the case"
    return report, data


def destination(report: dict) -> Path:
    """result.json for the one sealed report of a paper; everything else goes under checks/."""
    folder = RELEASED_FOLDER / report["paper_id"]
    if (report["status"], report["mode"]) == (RELEASED, SEALED):
        return folder / "result.json"
    return folder / "checks" / f"{report['run_id']}.json"


def fetch(outbox, repository, rules=None, params=None) -> list[Outcome]:
    """Copy every good report. Nothing is ever overwritten, and nothing in the outbox is changed."""
    repository = Path(repository)
    rules, params = rules or load_rules(), params or load_params()
    outcomes = []
    for number, path in enumerate(sorted(Path(outbox).glob("*.json")), start=1):
        checked = check_report_file(path, repository, rules, params)
        if isinstance(checked, str):
            outcomes.append(Outcome(number, checked))
            continue
        report, data = checked
        relative = destination(report)
        target = repository / relative
        if target.exists():
            same = target.read_bytes() == data
            status = ALREADY_THERE if same else "a different report is already there"
            outcomes.append(Outcome(number, status, relative.as_posix()))
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        signature_path(target).write_bytes(signature_path(path).read_bytes())
        target.write_bytes(data)
        for copy in (target, signature_path(target)):
            hide_time(copy, report["run_id"])
        outcomes.append(Outcome(number, COPIED, relative.as_posix()))
    return outcomes


def verify_released(repository, rules=None, params=None) -> list[str]:
    """Problems with anything under results/released/, with file names. Empty when all is well."""
    return [f"{path}: {problem}" for path, problem in released_problems(repository, rules, params)]


def released_problems(repository, rules=None, params=None) -> list[tuple[str, str]]:
    """(relative path, fixed phrase) for each problem under results/released/. Run by continuous integration."""
    repository = Path(repository)
    folder = repository / RELEASED_FOLDER
    rules, params = rules or load_rules(), params or load_params()
    if not folder.is_dir():
        return []
    problems = []
    good = set()
    for path in sorted(folder.rglob("*.json")):
        checked = check_report_file(path, repository, rules, params)
        if isinstance(checked, str):
            problems.append((path.relative_to(repository).as_posix(), checked))
        elif repository / destination(checked[0]) != path:
            problems.append((path.relative_to(repository).as_posix(), "in the wrong place"))
        good |= {path, signature_path(path)}
    strangers = [path for path in sorted(folder.rglob("*")) if path.is_file() and path not in good]
    return problems + [(path.relative_to(repository).as_posix(), "not a report") for path in strangers]
