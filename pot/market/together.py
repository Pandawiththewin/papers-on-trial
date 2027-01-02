"""Judging the papers of the market list together, and checking every public market record.

An outcome depends on all papers at once, because the adjustment for luck looks at the whole family of tests. The
step that needs the monthly returns, the bootstrap, runs once every listed paper has a sealed run or is recorded as
not tested. Everything else can be worked out again from the public records by anyone.
"""

import hashlib
import json
import math
import re
import warnings
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from pot.market.realrun import SERIES_FOLDER, RunRefused, common_fields, listed_ids, real_setting
from pot.market.record import (
    CHECK, CHECKS_FAILED, FOLDER, JOINT, JOINT_FILE, MAX_CHECKS, NOT_TESTED, NOT_TESTED_FILE, SCHEMA, SEALED, SEALED_FILE, TOO_FEW_CHANGES, WINDOWS,
    RecordError, from_bytes, rounded, to_bytes,
)  # fmt: skip
from pot.market.rules import load_market_rules
from pot.market.spec import load_market_spec
from pot.public.series import find_series
from pot.stats.multiplicity import by_adjust, holm_adjust
from pot.stats.params import VerdictParams, load_params
from pot.stats.pooled import Estimate, pooled_decay
from pot.stats.se import series_stats
from pot.stats.together import PaperSeries, panel, stricter_check
from pot.stats.verdict import StrategyStats, Verdict, judge
from pot.stats.windows import GAP, IN_SAMPLE, POST_PUB, window_labels
from pot.trial.anchor import compare_with_paper
from pot.trial.check_case import FROZEN, SPEC, TARGETS, check_case
from pot.trial.targets import load_targets

ENGINE_WINDOWS = dict(zip(WINDOWS, (IN_SAMPLE, GAP, POST_PUB)))
TOLERANCE = 1e-6  # the series on this computer against the published averages


@dataclass(frozen=True)
class MarketRecords:
    """Every record under results/released/market/ that fits the format."""

    sealed: dict[str, dict]
    not_tested: dict[str, dict]
    checks: dict[str, list[dict]]
    joint: dict | None
    hashes: dict[str, str]  # of each paper's last record, by paper


def _read(root: Path) -> tuple[MarketRecords, list[tuple[str, str]]]:
    folder = root / FOLDER
    records, problems = MarketRecords({}, {}, {}, None, {}), []
    joint = None
    for path in sorted(folder.rglob("*")) if folder.is_dir() else []:
        if path.is_dir():
            continue
        name, where = path.relative_to(root).as_posix(), path.relative_to(folder).parts
        try:
            data = path.read_bytes().replace(b"\r\n", b"\n")
            record = from_bytes(data)
        except RecordError as error:
            problems.append((name, str(error) if str(error) == "a practice record" else "does not fit the format"))
            continue
        kind = record["kind"]
        wanted = (JOINT_FILE,)
        if kind != JOINT:
            file = {CHECK: f"check-{record.get('number')}.json", SEALED: SEALED_FILE, NOT_TESTED: NOT_TESTED_FILE}[kind]
            wanted = (record["paper_id"], file)
        if where != wanted:
            problems.append((name, "in the wrong place"))
        elif kind == JOINT:
            joint = record
        elif kind == CHECK:
            records.checks.setdefault(record["paper_id"], []).append(record)
        else:
            (records.sealed if kind == SEALED else records.not_tested)[record["paper_id"]] = record
            records.hashes[record["paper_id"]] = hashlib.sha256(data).hexdigest()
    return MarketRecords(records.sealed, records.not_tested, records.checks, joint, records.hashes), problems


def _stats(record: dict) -> StrategyStats:
    """What the verdict needs, from the published averages."""

    def number(value):
        return math.nan if value is None else value

    own, post = record["windows"]["own"], record["windows"]["post"]
    return StrategyStats(
        record["paper_id"], "gross", number(own["t_plain"]), math.nan, number(own["mean"]), number(own["se_robust"]),
        number(post["mean"]), number(post["se_robust"]), post["months"],
    )  # fmt: skip


def market_verdicts(records: MarketRecords, params: VerdictParams) -> dict[str, Verdict]:
    """The outcome of every paper with a sealed run. The stricter check joins in once the papers were judged together."""
    stats = [_stats(record) for _, record in sorted(records.sealed.items())]
    if not stats:
        return {}
    still = decline = None
    if records.joint is not None:
        results = {row["paper_id"]: row for row in records.joint["results"]}
        still, decline = ({name: 1.0 if row[test]["bootstrap"] is None else row[test]["bootstrap"] for name, row in results.items()}
                          for test in ("still_works", "decline"))  # fmt: skip
    return {verdict.paper_id: verdict for verdict in judge(stats, params, still, decline)}


# ---- judging together ----


def _series(root: Path, record: dict, params: VerdictParams) -> PaperSeries:
    """A paper's monthly returns from this computer. They must be the ones the sealed run wrote."""
    paper = record["paper_id"]
    try:
        data = (root / SERIES_FOLDER / f"{paper}.json").read_bytes()
    except OSError:
        raise RunRefused(f"the monthly returns of {paper} are not on this computer") from None
    if hashlib.sha256(data).hexdigest() != record["series_sha256"]:
        raise RunRefused(f"the monthly returns of {paper} are not the ones of its sealed run")
    content, years = json.loads(data), record["years"]
    series = PaperSeries(content["months"], content["returns"], years["sample_start"], years["sample_end"], years["publication"])
    labels = window_labels(series.months, series.sample_start_year, series.sample_end_year, series.publication_year, params.data_end)
    for name, window in ENGINE_WINDOWS.items():
        published = record["windows"][name]
        stats = series_stats(np.asarray(series.returns)[labels == window], params.newey_west_lags)
        if stats.n != published["months"] or (published["mean"] is not None and abs(stats.mean - published["mean"]) > TOLERANCE):
            raise RunRefused(f"the monthly returns of {paper} do not give its published averages")
    return series


def _adjusted(verdicts: list[Verdict], test: str, bootstrap: dict[str, float]) -> dict[str, dict]:
    """The p-value of one test by paper, and what each way of allowing for luck makes of it."""
    p = np.array([getattr(verdict, f"p_{test}") for verdict in verdicts])
    q = np.array([getattr(verdict, f"q_{test}") for verdict in verdicts])
    inside = np.isfinite(p)
    by, holm = np.full(len(p), math.nan), np.full(len(p), math.nan)
    by[inside], holm[inside] = by_adjust(p[inside]), holm_adjust(p[inside])
    return {
        verdict.paper_id: {
            "p": rounded(p[i]), "bh": rounded(q[i]), "by": rounded(by[i]), "holm": rounded(holm[i]),
            "bootstrap": rounded(bootstrap[verdict.paper_id]) if inside[i] else None,
        }
        for i, verdict in enumerate(verdicts)
    }  # fmt: skip


def _pooled(returns, masks, params: VerdictParams) -> dict:
    def interval(estimate: Estimate) -> dict | None:
        numbers = {"mean": estimate.value, "low": estimate.low, "high": estimate.high}
        return None if not math.isfinite(estimate.value) else {name: rounded(value) for name, value in numbers.items()}

    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", "All-NaN", RuntimeWarning)  # a window in which no paper has a month
        found = pooled_decay(returns, masks[IN_SAMPLE], masks[GAP], masks[POST_PUB], params.bootstrap_draws,
                             params.bootstrap_mean_block_months, params.bootstrap_seed, params.retention_interval_level)  # fmt: skip
    papers = {name: int(masks[window].any(axis=0).sum()) for name, window in ENGINE_WINDOWS.items()}
    return {"level": params.retention_interval_level, "papers": papers, "own": interval(found.in_sample), "gap": interval(found.gap),
            "post": interval(found.post_pub)}  # fmt: skip


def joint_record(root: Path, records: MarketRecords, common: dict, params: VerdictParams) -> dict:
    """What is known only when all papers stand side by side. Averages and p-values, no series."""
    names = sorted(records.sealed)
    results, pooled = [], None
    if names:
        returns, masks = panel([_series(root, records.sealed[name], params) for name in names])
        stats = [_stats(records.sealed[name]) for name in names]
        still, decline = stricter_check(returns, masks, judge(stats, params), params)
        # Rounded first, so that the published numbers give the same badge.
        still, decline = ({name: rounded(p) for name, p in found.items()} for found in (still, decline))
        verdicts = judge(stats, params, still, decline)
        tests = {"still_works": _adjusted(verdicts, "still_works", still), "decline": _adjusted(verdicts, "decline", decline)}
        results = [
            {"paper_id": v.paper_id, "outcome": v.outcome, "reason": v.reason, "robust": v.robust, **{test: rows[v.paper_id] for test, rows in tests.items()}}
            for v in verdicts
        ]
        pooled = _pooled(returns, masks, params)
    return {"kind": JOINT, "records": _record_list(records), "results": results, "pooled": pooled, **common}


def _record_list(records: MarketRecords) -> list[dict]:
    return [{"paper_id": name, "file": SEALED_FILE if name in records.sealed else NOT_TESTED_FILE, "sha256": digest}
            for name, digest in sorted(records.hashes.items())]  # fmt: skip


def judge_all(root) -> dict:
    """Write all.json. Refused until every listed paper is finished, and when it is there already."""
    root = Path(root).resolve()
    version, commit = real_setting(root, None)
    if (root / FOLDER / JOINT_FILE).exists():
        raise RunRefused("the papers have been judged together already")
    problems = market_problems(root)
    if problems:
        raise RunRefused(f"{len(problems)} market records fail verify-released")
    records, _ = _read(root)
    open_papers = [name for name in listed_ids(root) if name not in records.hashes]
    if open_papers:
        raise RunRefused(f"not finished yet: {', '.join(open_papers)}")
    record = joint_record(root, records, common_fields(SCHEMA, version, commit), load_params())
    with (root / FOLDER / JOINT_FILE).open("xb") as file:
        file.write(to_bytes(record))
    return record


# ---- checking the public records ----


def _paper_problem(root: Path, record: dict, params: VerdictParams) -> str | None:
    """What a record of one paper says, against the files of its case."""
    case = root / "cases" / record["paper_id"]
    if record["kind"] == NOT_TESTED:
        return None
    windows = {"own": record["own"]} if record["kind"] == CHECK else record["windows"]
    years = record["years"]
    limits = {"own": (years["sample_start"], years["sample_end"]), "gap": (years["sample_end"] + 1, years["publication"]),
              "post": (years["publication"] + 1, params.data_end // 100)}  # fmt: skip
    for name, window in windows.items():
        if window["months"] and not limits[name][0] <= window["first_month"] // 100 <= window["last_month"] // 100 <= limits[name][1]:
            return "a window holds months of other years"
    if record["kind"] == SEALED:
        if record["windows"]["post"]["last_month"] != params.data_end:
            return "does not run to the last month of the data"
        if record["windows"]["post"]["position_changes"] < load_market_rules().min_position_changes:
            return "has too few position changes after publication"
        if record["blocks"] and record["blocks"][-1]["last_year"] != params.data_end // 100:
            return "the blocks do not end with the data"
        if not (case / FROZEN).is_file():
            return "its case is not frozen"
        gate = next(gate for gate in check_case(case, None).gates if gate.name == "frozen files")
        if gate.status != "PASS":
            return "its case changed after the freeze"
    if not _same_files(case, record):
        return None if record["kind"] == CHECK else "the case has other files than the run had"  # a check run may be of older files
    try:
        spec, targets = load_market_spec(case / SPEC), load_targets(case / TARGETS, record["paper_id"])
        labels = list(dict.fromkeys(find_series(name).label for name in spec.traded))
    except Exception:
        return "its case does not load"
    if years != {"sample_start": spec.sample_start_year, "sample_end": spec.sample_end_year, "publication": spec.publication_year}:
        return "has other years than its case"
    if record["built_on"] != labels:
        return "does not say whose returns it is built on"
    own, given = windows["own"], record["comparison"]
    if own["mean"] is None or own["t_plain"] is None:
        return "has no average for the paper's own years"
    found = compare_with_paper(targets, own["mean"], own["t_plain"], spec.sign)
    if given != {"verdict": found.verdict, "mean_ratio": rounded(found.mean_ratio, 2), "t_ratio": rounded(found.t_ratio, 2), "reason": found.reason}:
        return "compares itself with the paper in another way than the rules"
    return None


def _same_files(case: Path, record: dict) -> bool:
    """Whether the case on this computer has the files of the run."""
    return all(
        (case / name).is_file() and hashlib.sha256((case / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == digest
        for name, digest in record["frozen"].items()
    )


def _order_problem(paper: str, records: MarketRecords) -> str | None:
    """The records of a paper must tell one story: at most three check runs, then one end."""
    checks = sorted(records.checks.get(paper, []), key=lambda record: record["number"])
    if [record["number"] for record in checks] != list(range(1, len(checks) + 1)):
        return "a check run is missing"
    if paper in records.sealed and paper in records.not_tested:
        return "both tested and not tested"
    if paper in records.sealed and not (checks and checks[-1]["passed"] and checks[-1]["frozen"] == records.sealed[paper]["frozen"]):
        return "sealed without a check run of the same files that passed"
    closed = records.not_tested.get(paper)
    if closed and closed["why"] == CHECKS_FAILED and (len(checks) < MAX_CHECKS or any(record["passed"] for record in checks)):
        return f"has not failed {MAX_CHECKS} check runs"
    if closed and closed["why"] == TOO_FEW_CHANGES and not (checks and checks[-1]["passed"]):
        return "was not run, so its position changes are not known"
    return None


def _joint_problem(records: MarketRecords, listed: list[str], params: VerdictParams) -> str | None:
    """The outcomes must follow from the sealed records, and the badges from the published p-values."""
    joint = records.joint
    if joint["records"] != _record_list(records) or sorted(records.hashes) != sorted(listed):
        return "rests on other records than the ones here"
    verdicts = market_verdicts(records, params) if [row["paper_id"] for row in joint["results"]] == sorted(records.sealed) else None
    if verdicts is None:
        return "does not judge every sealed paper once"
    for test in ("still_works", "decline"):
        bootstrap = {row["paper_id"]: row[test]["bootstrap"] for row in joint["results"]}
        expected = _adjusted(list(verdicts.values()), test, {name: 1.0 if p is None else p for name, p in bootstrap.items()})
        if {row["paper_id"]: row[test] for row in joint["results"]} != expected:
            return "has other p-values than its records give"
    for row in joint["results"]:
        verdict = verdicts[row["paper_id"]]
        if (row["outcome"], row["reason"], row["robust"]) != (verdict.outcome, verdict.reason, verdict.robust):
            return "has another outcome than its records give"
    if (joint["pooled"] is None) != (not records.sealed):
        return "lacks the average over all papers"
    return None


def market_problems(root, params: VerdictParams | None = None) -> list[tuple[str, str]]:
    """(path, fixed phrase) for each problem under results/released/market/. Needs no data and no monthly series."""
    root, params = Path(root), params or load_params()
    records, problems = _read(root)
    everything = [*records.sealed.values(), *records.not_tested.values(), *(row for rows in records.checks.values() for row in rows)]
    if not everything and records.joint is None:
        return problems
    listed = listed_ids(root)
    for record in everything:
        file = {CHECK: f"check-{record.get('number')}.json", SEALED: SEALED_FILE, NOT_TESTED: NOT_TESTED_FILE}[record["kind"]]
        problem = _paper_problem(root, record, params) if record["paper_id"] in listed else "not on the market list"
        if problem:
            problems.append(((FOLDER / record["paper_id"] / file).as_posix(), problem))
    for paper in sorted({record["paper_id"] for record in everything}):
        if problem := _order_problem(paper, records):
            problems.append(((FOLDER / paper).as_posix(), problem))
    if records.joint is not None and (problem := _joint_problem(records, listed, params)):
        problems.append(((FOLDER / JOINT_FILE).as_posix(), problem))
    return problems


def read_market_records(root) -> MarketRecords:
    """The records of a repository whose market_problems are none."""
    return _read(Path(root))[0]


def is_market_path(path: str) -> bool:
    """Whether a path below the repository is one of the market records, which the vault's own check does not know."""
    return re.match(rf"{FOLDER.as_posix()}/", path) is not None
