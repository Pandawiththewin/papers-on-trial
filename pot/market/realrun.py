"""The two real runs of a whole-market case on public data: the check run and the sealed run.

A check run sees the paper's own years only. It compares the rebuild with the number the paper reports. A paper
has three at most. The sealed run sees every year through the end of the data, once, and only after a check run of
the very same files has passed. Both refuse while the project's rules or the case are not frozen.

A practice run does the same on made-up source files. Its records have another format, carry version "draft" and
go to a folder that git ignores.
"""

import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from pot.battery.run import CheckResult, check_result
from pot.market.activity import WindowActivity, position_change_screen, window_activity
from pot.market.battery import check_frozen, check_poison, check_truncation, lint_market_source
from pot.market.engine import MarketRun
from pot.market.judge import market_strategy_stats
from pot.market.record import (
    ACCEPTED, CHECK, CHECKS_FAILED, FOLDER, MAX_CHECKS, MIN_BLOCK_YEARS, NOT_TESTED, NOT_TESTED_FILE, PAPER_ID, PRACTICE_SCHEMA, SCHEMA,
    SEALED, SEALED_FILE, SUM_DECIMALS, TOO_FEW_CHANGES, WHY, WINDOWS, RecordError, from_bytes, rounded, to_bytes,
)  # fmt: skip
from pot.market.rules import load_market_rules
from pot.market.runner import run_market_case
from pot.market.spec import MarketSpec, load_market_spec
from pot.protocol import ProtocolError, frozen_version
from pot.public.build import CaseData, PublicDataError, case_data
from pot.public.layout import LayoutError
from pot.public.store import StoreError
from pot.stats.params import VerdictParams, load_params
from pot.stats.windows import GAP, IN_SAMPLE, POST_PUB
from pot.trial.anchor import compare_with_paper
from pot.trial.check_case import CODE, FROZEN, SPEC, TARGETS, check_case
from pot.trial.judge import window_stats
from pot.trial.targets import load_targets
from pot.vault.rules import load_rules

REPOSITORY = Path(__file__).resolve().parents[2]
MARKET_LIST = Path("protocol") / "lists" / "market_papers.yaml"
PUBLIC_FOLDER = Path("data") / "public"
SERIES_FOLDER = Path("data") / "market-series"  # git ignores it: the monthly returns of each sealed run
PRACTICE_FOLDER = Path("data") / "practice"
ENGINE_WINDOWS = dict(zip(WINDOWS, (IN_SAMPLE, GAP, POST_PUB)))
NO_COMMIT = "0" * 40


class RunRefused(ValueError):
    """The run did not start, or stopped before any result was written. The message says why."""


# ---- what is known before a run ----


def listed_ids(root) -> list[str]:
    """The ids of the frozen market list, without the reserves."""
    raw = yaml.safe_load((Path(root) / MARKET_LIST).read_text(encoding="utf-8"))
    return [str(row["id"]) for row in raw["papers"]]


def _git(root: Path, *words: str) -> str:
    answer = subprocess.run(["git", "-C", str(root), *words], capture_output=True, text=True, encoding="utf-8", check=False)
    if answer.returncode:
        raise RunRefused("git does not answer, and a real run must name the commit it ran")
    return answer.stdout


def current_commit(root: Path, *paths: str) -> str:
    """The commit of the code. Refused when a file that matters differs from it."""
    if _git(root, "status", "--porcelain", "--untracked-files=all", "--", *paths).strip():
        raise RunRefused(f"commit your changes first: something under {', '.join(paths)} is not in the last commit")
    return _git(root, "rev-parse", "HEAD").strip()


def ever_committed(root: Path, paper_id: str) -> set[str]:
    """The names of every record a paper has ever had. Deleting one does not give a run back."""
    folder = (FOLDER / paper_id).as_posix()
    names = _git(root, "log", "--format=", "--name-only", "--no-renames", "HEAD", "--", folder).split("\n")
    return {name.removeprefix(f"{folder}/") for name in names if name}


def _frozen_hashes(case: Path) -> dict[str, str]:
    return dict(yaml.safe_load((case / FROZEN).read_text(encoding="utf-8")))


class _Setting:
    """Where a run reads and writes, and what it may claim about itself."""

    def __init__(self, case_dir, root, public_folder, practice: bool, battery):
        self.root, self.case, self.practice = Path(root).resolve(), Path(case_dir).resolve(), practice
        self.paper_id = self.case.name
        self.public = Path(public_folder) if public_folder else self.root / PUBLIC_FOLDER
        base = self.root / PRACTICE_FOLDER if practice else self.root
        self.folder = base / FOLDER / self.paper_id
        self.series = base / SERIES_FOLDER / f"{self.paper_id}.json"
        self.schema = PRACTICE_SCHEMA if practice else SCHEMA
        self.version, self.commit = ("draft", NO_COMMIT) if practice else self._real(battery)
        self.spec: MarketSpec = load_market_spec(self.case / SPEC)
        if self.spec.paper_id != self.paper_id:
            raise RunRefused("the spec has the paper_id of another paper")
        if practice:
            self.hashes = {name: _text_hash(self.case / name) for name in (SPEC, CODE, TARGETS)}
        else:
            self.hashes = _frozen_hashes(self.case)

    def _real(self, battery) -> tuple[str, str]:
        version, commit = real_setting(self.root, self.paper_id, f"cases/{self.paper_id}")
        if self.case != self.root / "cases" / self.paper_id:
            raise RunRefused("the case must stand in the folder cases of this project")
        if not (self.case / FROZEN).is_file():
            raise RunRefused("the case is not frozen; freeze-case does that")
        check = check_case(self.case, battery)
        if not check.passed or not check.has_code:
            raise RunRefused("the case fails check-case: " + "; ".join(gate.line() for gate in check.gates if gate.status == "FAIL"))
        return version, commit

    def common(self) -> dict:
        return common_fields(self.schema, self.version, self.commit)

    def read(self, name: str) -> dict:
        return from_bytes((self.folder / name).read_bytes(), self.practice)

    def write(self, name: str, record: dict) -> Path:
        """Never over a file that is there."""
        data = to_bytes(record)
        self.folder.mkdir(parents=True, exist_ok=True)
        with (self.folder / name).open("xb") as file:
            file.write(data)
        return self.folder / name


def _text_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def real_setting(root: Path, paper_id: str | None, *more: str) -> tuple[str, str]:
    """The frozen version and the commit of a real run. Refused while the rules are not frozen."""
    try:
        version = frozen_version(root)
    except ProtocolError:
        raise RunRefused("a frozen rule was changed without an entry in DEVIATIONS.md; verify-protocol says which") from None
    if version is None:
        raise RunRefused("the project's rules are not frozen yet")
    if paper_id is not None and (not re.fullmatch(PAPER_ID, paper_id) or paper_id not in listed_ids(root)):
        raise RunRefused("the paper is not on the frozen market list")
    return version, current_commit(root, "pot", "protocol", FOLDER.as_posix(), *more)


def common_fields(schema: str, version: str, commit: str) -> dict:
    return {"schema": schema, "protocol_version": version, "commit": commit, "ran": datetime.now(timezone.utc).date().isoformat()}


# ---- the parts of a record ----


def _load_data(setting: _Setting, last: str) -> CaseData:
    try:
        found = case_data(setting.spec, setting.public, last)
    except (PublicDataError, LayoutError, StoreError) as error:
        raise RunRefused(f"the public data is not ready: {error}") from None
    if {copy.practice for copy in found.copies} != {setting.practice}:
        raise RunRefused("made-up source files in a real run" if not setting.practice else "a practice run needs made-up source files")
    for notice in found.notices:
        print(f"note: {notice}")
    return found


def _lookahead(case: Path, data, with_later_years: bool) -> list[dict]:
    """The look-ahead checks on the data of this run. A failed one stops the run, and its counts are not repeated."""

    def no_words(report) -> str:
        return ""

    checks: list[CheckResult] = [
        check_result("lint", lambda: lint_market_source((case / CODE).read_text(encoding="utf-8")), no_words),
        check_result("truncation", lambda: check_truncation(case, data), no_words),
        check_result("poison", lambda: check_poison(case, data), no_words),
    ]
    if with_later_years:
        checks.append(check_result("frozen", lambda: check_frozen(case, data), no_words))
    failed = [check.name for check in checks if check.status != "pass"]
    if failed:
        raise RunRefused(f"look-ahead checks failed on the real data: {', '.join(failed)}")
    return [{"name": check.name, "result": "pass"} for check in checks]


def _statistics(spec: MarketSpec, monthly: pd.DataFrame, window: str, params: VerdictParams) -> dict:
    """Averages over one window. None where it has too few months for any."""
    first_year, last_year = {
        IN_SAMPLE: (spec.sample_start_year, spec.sample_end_year),
        GAP: (spec.sample_end_year + 1, spec.publication_year),
        POST_PUB: (spec.publication_year + 1, params.data_end // 100),
    }[window]
    months = [int(month) for month in monthly["yyyymm"] if first_year <= month // 100 <= last_year]
    stats = window_stats(spec, monthly, window, params)
    enough = stats.n >= load_rules().min_months_for_statistics
    numbers = {name: rounded(getattr(stats, name)) if enough else None for name in ("mean", "se_robust", "t_plain", "t_robust")}
    return {"first_month": months[0] if months else None, "last_month": months[-1] if months else None, "months": stats.n, **numbers}


def _trading(activity: WindowActivity, enough: bool) -> dict:
    cost = activity.break_even_cost
    return {
        "periods": activity.periods,
        "position_changes": activity.position_changes,
        "turnover": rounded(activity.turnover_per_period) if enough else None,
        "break_even_one_way": rounded(cost) if enough and cost > 0 else None,  # none when the return was not positive to begin with
    }


def block_sums(monthly: pd.DataFrame, first_year: int) -> list[dict]:
    """The strategy less its benchmark, added up over blocks of five calendar years. The last block takes the rest."""
    monthly = monthly[monthly["yyyymm"] // 100 >= first_year]
    if monthly.empty:
        return []
    first, last = int(monthly["yyyymm"].iloc[0]) // 100, int(monthly["yyyymm"].iloc[-1]) // 100
    count = (last - first + 1) // MIN_BLOCK_YEARS
    blocks = []
    for number in range(count):
        start = first + number * MIN_BLOCK_YEARS
        end = last if number == count - 1 else start + MIN_BLOCK_YEARS - 1
        rows = monthly[(monthly["yyyymm"] // 100).between(start, end)]
        total = float((rows["strategy"] - rows["benchmark"]).sum())
        blocks.append({"first_year": start, "last_year": end, "months": len(rows), "sum": rounded(total, SUM_DECIMALS)})
    return blocks


def _comparison(setting: _Setting, own: dict) -> dict:
    """Against the number the paper reports, by protocol/replication_bands.yaml."""
    if own["mean"] is None or own["t_plain"] is None:
        raise RunRefused("the data holds too few months of the paper's own years")
    targets = load_targets(setting.case / TARGETS, setting.paper_id)
    found = compare_with_paper(targets, own["mean"], own["t_plain"], setting.spec.sign)
    return {
        "verdict": found.verdict,
        "mean_ratio": rounded(found.mean_ratio, 2),
        "t_ratio": rounded(found.t_ratio, 2),
        "reason": found.reason,
    }


def _run_fields(setting: _Setting, found: CaseData) -> dict:
    spec = setting.spec
    return {
        "paper_id": setting.paper_id,
        "frozen": setting.hashes,
        "years": {"sample_start": spec.sample_start_year, "sample_end": spec.sample_end_year, "publication": spec.publication_year},
        "sources": [
            {"source": copy.source, "file": copy.file, "sha256": copy.sha256, "size": copy.size, "downloaded": copy.downloaded}
            for copy in found.copies
        ],
        "built_on": list(found.labels),
        **setting.common(),
    }


def _run(setting: _Setting, data) -> MarketRun:
    """A case's own error could quote data, so only its kind is told."""
    try:
        return run_market_case(setting.case, data)
    except Exception as error:
        raise RunRefused(f"the case stopped with {type(error).__name__}") from None


# ---- the two runs ----


def _must_be_open(setting: _Setting) -> None:
    for name in (SEALED_FILE, NOT_TESTED_FILE):
        if (setting.folder / name).exists():
            raise RunRefused(f"the paper is finished: it has a {name}")
    if not setting.practice and SEALED_FILE in ever_committed(setting.root, setting.paper_id):
        raise RunRefused("the paper had its sealed run, and the record of it is missing")


def _checks(setting: _Setting) -> list[dict]:
    """The records of the check runs so far, in order."""
    here = {path.name for path in setting.folder.glob("check-*.json")}
    past = set() if setting.practice else {name for name in ever_committed(setting.root, setting.paper_id) if name.startswith("check-")}
    names = [f"check-{number}.json" for number in range(1, len(here) + 1)]
    if here != set(names) or not past <= here:
        raise RunRefused("a record of an earlier check run is missing")
    return [setting.read(name) for name in names]


def check_run(case_dir, root=REPOSITORY, public_folder=None, practice: bool = False, battery=None) -> dict:
    """The strategy in the paper's own years only, against the number in the paper."""
    setting = _Setting(case_dir, root, public_folder, practice, battery)
    _must_be_open(setting)
    done = _checks(setting)
    if len(done) >= MAX_CHECKS:
        raise RunRefused(f"the paper has had its {MAX_CHECKS} check runs")
    if done and done[-1]["passed"] and done[-1]["frozen"] == setting.hashes:
        raise RunRefused("these files have passed a check run already")
    end = setting.spec.sample_end_year
    found = _load_data(setting, f"{end}-12-31")  # nothing later is even read into the run
    lookahead = _lookahead(setting.case, found.data, with_later_years=False)
    run = _run(setting, found.data)
    own = _statistics(setting.spec, run.monthly, IN_SAMPLE, load_params())
    comparison = _comparison(setting, own)
    record = {
        "kind": CHECK,
        "number": len(done) + 1,
        "passed": comparison["verdict"] in ACCEPTED,
        "own": own,
        "comparison": comparison,
        "lookahead": lookahead,
        **_run_fields(setting, found),
    }
    setting.write(f"check-{record['number']}.json", record)
    return record


def sealed_run(case_dir, root=REPOSITORY, public_folder=None, practice: bool = False, battery=None) -> dict:
    """The strategy in every year through the end of the data. Once per paper."""
    setting = _Setting(case_dir, root, public_folder, practice, battery)
    _must_be_open(setting)
    done = _checks(setting)
    if not done or not done[-1]["passed"]:
        raise RunRefused("the last check run has not passed, or there was none")
    if done[-1]["frozen"] != setting.hashes:
        raise RunRefused("the files of the case changed after the check run that passed")
    params, rules, spec = load_params(), load_market_rules(), setting.spec
    last = pd.Timestamp(params.data_end // 100, params.data_end % 100, 1) + pd.offsets.MonthEnd(0)
    found = _load_data(setting, last)
    lookahead = _lookahead(setting.case, found.data, with_later_years=True)
    run = _run(setting, found.data)
    if int(run.monthly["yyyymm"].iloc[-1]) != params.data_end:
        raise RunRefused(f"the returns do not run to the last month of the data, {params.data_end}")
    screen = position_change_screen(spec, run, rules, params)
    if not screen.passed:
        reason = f"The strategy changes its position {screen.count} times after publication, and the rules ask for {screen.minimum}."
        return _write_not_tested(setting, TOO_FEW_CHANGES, reason)
    activity = window_activity(spec, run, rules, params)
    windows = {}
    for name, window in ENGINE_WINDOWS.items():
        statistics = _statistics(spec, run.monthly, window, params)
        windows[name] = {**statistics, **_trading(activity[window], statistics["mean"] is not None)}
    record = {
        "kind": SEALED,
        "windows": windows,
        "blocks": block_sums(run.monthly, spec.sample_start_year),
        "comparison": _comparison(setting, windows["own"]),
        "lookahead": lookahead,
        **_run_fields(setting, found),
    }
    data = series_bytes(setting.paper_id, run.monthly, practice)
    record["series_sha256"] = hashlib.sha256(data).hexdigest()
    to_bytes(record)  # a record that does not fit must not leave a series behind
    setting.series.parent.mkdir(parents=True, exist_ok=True)
    setting.series.write_bytes(data)
    setting.write(SEALED_FILE, record)
    return record


def series_bytes(paper_id: str, monthly: pd.DataFrame, practice: bool) -> bytes:
    """The local file with the judged return of every month. It is never published."""
    content = {
        "paper_id": paper_id,
        "practice": practice,
        "months": [int(month) for month in monthly["yyyymm"]],
        "returns": [float(value) for value in monthly["ret_ls"]],
    }
    return (json.dumps(content, indent=0) + "\n").encode("ascii")


def _write_not_tested(setting: _Setting, why: str, reason: str) -> dict:
    record = {"kind": NOT_TESTED, "paper_id": setting.paper_id, "why": why, "reason": reason, **setting.common()}
    setting.write(NOT_TESTED_FILE, record)
    return record


def record_not_tested(paper_id: str, why: str, reason: str, root=REPOSITORY) -> dict:
    """Close a listed paper without a result. It stays in the count, and the reason is published."""
    root = Path(root).resolve()
    if why not in WHY or why == TOO_FEW_CHANGES:
        raise RunRefused("only a sealed run finds that a strategy trades too seldom" if why == TOO_FEW_CHANGES else "no such reason")
    version, commit = real_setting(root, paper_id)
    folder = root / FOLDER / paper_id
    for name in (SEALED_FILE, NOT_TESTED_FILE):
        if (folder / name).exists():
            raise RunRefused(f"the paper is finished: it has a {name}")
    failed = [not from_bytes(path.read_bytes())["passed"] for path in folder.glob("check-*.json")]
    if why == CHECKS_FAILED and (len(failed) < MAX_CHECKS or not all(failed)):
        raise RunRefused(f"the paper has not failed {MAX_CHECKS} check runs")
    record = {"kind": NOT_TESTED, "paper_id": paper_id, "why": why, "reason": " ".join(reason.split()), **common_fields(SCHEMA, version, commit)}
    try:
        data = to_bytes(record)
    except RecordError:
        raise RunRefused("the reason must be a plain sentence of 10 to 400 letters") from None
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / NOT_TESTED_FILE).open("xb") as file:
        file.write(data)
    return record

