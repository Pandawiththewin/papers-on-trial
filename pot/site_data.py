"""Write the files the site reads, from the sealed releases, the case folders and the two paper lists.

Nothing else is read: no clock, no made-up data, no file the site holds already. Every statistic comes
from the project's own functions. What an outcome needs but no input supplies is not guessed: the paper
is then listed without an outcome, and the site says what is missing. site/DATA.md describes the files.
"""

import json
import math
import re
import warnings
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from pot import site_contract
from pot.data.months import month_index, month_range
from pot.site_contract import WINDOWS, ContractError, check_fields
from pot.stats.bootstrap import romano_wolf_decline, romano_wolf_still_works
from pot.stats.params import VerdictParams, load_params
from pot.stats.pooled import Estimate, pooled_decay
from pot.stats.verdict import (
    FADED, LABELS, NEVER_WORKED, NO_PROFIT_AFTER_COSTS, STILL_WORKS, TOO_EARLY, StrategyStats, Verdict, judge,
)  # fmt: skip
from pot.stats.windows import GAP, IN_SAMPLE, POST_PUB, window_labels
from pot.trial.anchor import FAIL, MARGINAL, NOT_COMPARABLE, PASS, compare_with_paper
from pot.trial.check_case import CODE, FROZEN, NOT_RUN, SPEC, TARGETS, check_case, load_case_spec
from pot.trial.check_case import PASS as GATE_PASS
from pot.trial.judge import strategy_stats, window_stats
from pot.trial.kind import MARKET, STOCK
from pot.trial.spec import CaseSpec
from pot.trial.targets import Targets, load_targets
from pot.vault.dates import midnight
from pot.vault.fetch import RELEASED_FOLDER, monthly_returns, released_problems
from pot.vault.release import WINDOW_NAMES, window_statistics
from pot.vault.report import PAPER_ID, SEALED, from_bytes, released_by_window
from pot.vault.rules import ReleaseRules, load_rules

PLANNED = 100  # design, section 2
SITE_FOLDER = Path("site") / "data"
LISTS = {STOCK: "stock_papers.yaml", MARKET: "market_papers.yaml"}
SCHEMA = "pot.site/1"
REVIEW = "review.md"
FROZEN_GATE = "frozen files"  # the name check-case gives to the comparison with frozen.yaml

# The states of a paper, in the order it goes through them. All but the last are papers without an outcome.
LISTED, RULES_WRITTEN, CODED, WAITING_FOR_DATA = "listed", "rules_written", "coded", "waiting_for_data"
FROZEN_STATE, NEEDS_OUTSIDE_SERIES, FINISHED = "frozen", "needs_outside_series", "finished"

# Why a paper has its outcome, by the outcome and the reason the verdict gives. A card never says it in other words.
REASONS = {
    (NEVER_WORKED, "not_reproduced"): "In the paper's own years, before costs, the average return is too close to zero "
    "to rule out luck, in our rebuild and in the outside check.",
    (TOO_EARLY, "short_record"): "Too few months have passed since publication to test the strategy.",
    (STILL_WORKS, ""): "The average return after publication is above zero by more than luck explains.",
    (STILL_WORKS, "weaker"): "The average return after publication is above zero by more than luck explains, "
    "but it is also lower than in the paper's own years by more than luck explains.",
    (NO_PROFIT_AFTER_COSTS, ""): "Once trading costs are taken off, the average return in the paper's own years "
    "is too close to zero to rule out luck.",
    (FADED, ""): "The average return after publication is lower than in the paper's own years by more than luck explains.",
    (TOO_EARLY, "inconclusive"): "The return after publication is too uncertain: it is neither clearly above zero "
    "nor clearly lower than in the paper's own years.",
}
REPLICATION = {
    PASS: "matched",
    MARGINAL: "approximately_matched",
    FAIL: "not_matched",
    NOT_COMPARABLE: "not_comparable",
}
SHARES = {"closing_quotes": "quotes", "estimated": "estimated", "similar_stock": "filled", "rule_of_thumb": "table"}
SCALES = {"half": 0.5, "double": 2.0}


class SiteDataError(ValueError):
    """The site's files cannot be written from these inputs. Nothing was written."""


@dataclass(frozen=True)
class ListedPaper:
    """A paper as the frozen lists give it."""

    id: str
    authors: tuple[str, ...]
    year: int
    journal: str
    kind: str
    category: str | None  # the family of a whole-market paper; the stock list has none


@dataclass(frozen=True)
class Released:
    """A paper with a sealed release, and its monthly returns before and after costs."""

    paper: ListedPaper
    spec: CaseSpec
    targets: Targets
    report: dict
    gross: pd.DataFrame
    net: pd.DataFrame


# ---- reading the inputs ----


def _authors(text: str) -> tuple[str, ...]:
    """"A, B and C" and "A, B, and C" as three names."""
    return tuple(name.strip() for name in re.split(r",\s*(?:and\s+)?|\s+and\s+", text) if name.strip())


def listed_papers(repository: Path) -> list[ListedPaper]:
    """The papers of both lists, without the reserves, in the order of their ids."""
    papers = []
    for kind, file in LISTS.items():
        path = repository / "protocol" / "lists" / file
        try:
            for row in yaml.safe_load(path.read_text(encoding="utf-8"))["papers"]:
                category = row["family"] if kind == MARKET else None
                papers.append(ListedPaper(row["id"], _authors(row["authors"]), row["year"], row["journal"], kind, category))
        except (OSError, yaml.YAMLError, KeyError, TypeError) as error:
            raise SiteDataError(f"protocol/lists/{file} cannot be read ({type(error).__name__})") from None
    wrong = [str(paper.id) for paper in papers if not re.fullmatch(PAPER_ID, str(paper.id))]
    if wrong:
        raise SiteDataError(f"the lists hold ids that are not allowed: {', '.join(wrong)}")
    twice = sorted(name for name, count in Counter(paper.id for paper in papers).items() if count > 1)
    if twice:
        raise SiteDataError(f"on the lists more than once: {', '.join(twice)}")
    if len(papers) != PLANNED:
        raise SiteDataError(f"the two lists hold {len(papers)} papers, not {PLANNED}")
    return sorted(papers, key=lambda paper: paper.id)


def _spec(case: Path, paper: ListedPaper):
    try:
        spec = load_case_spec(case)
    except Exception as error:  # the message of an unexpected error is withheld, as check-case does
        raise SiteDataError(f"cases/{paper.id}/{SPEC} does not load ({type(error).__name__}); check-case says why") from None
    if spec.paper_id != paper.id:
        raise SiteDataError(f"cases/{paper.id}/{SPEC} has the paper_id of another paper")
    kind = STOCK if isinstance(spec, CaseSpec) else MARKET
    if kind != paper.kind:
        raise SiteDataError(f"{paper.id} is a {kind} case, but stands on the list of {paper.kind} papers")
    return spec


def _check_frozen(case: Path, paper: ListedPaper) -> None:
    gate = next(gate for gate in check_case(case, None).gates if gate.name == FROZEN_GATE)
    if gate.status == NOT_RUN:
        raise SiteDataError(f"{paper.id} has a release, but its case is not frozen")
    if gate.status != GATE_PASS:
        raise SiteDataError(f"the frozen files of {paper.id} do not match: {gate.reason}")


def _state(repository: Path, paper: ListedPaper) -> str:
    """How far a paper without a sealed release has come, from the files that exist."""
    case = repository / "cases" / paper.id
    if (case / FROZEN).is_file():
        _check_frozen(case, paper)
        tried = (repository / RELEASED_FOLDER / paper.id).is_dir()  # some report has come out of the vault
        return FROZEN_STATE if tried else WAITING_FOR_DATA
    if not (case / SPEC).is_file():
        return LISTED
    return CODED if (case / CODE).is_file() else RULES_WRITTEN


def _released(repository: Path, paper: ListedPaper, params: VerdictParams) -> Released:
    case = repository / "cases" / paper.id
    _check_frozen(case, paper)
    spec = _spec(case, paper)
    try:
        targets = load_targets(case / TARGETS, spec.paper_id)
    except Exception as error:
        raise SiteDataError(f"cases/{paper.id}/{TARGETS} does not load ({type(error).__name__}); check-case says why") from None
    report = from_bytes((repository / RELEASED_FOLDER / paper.id / "result.json").read_bytes())
    if not report["series"] or report["series"][-1]["month"] != params.data_end:
        raise SiteDataError(f"the release of {paper.id} does not run to the last month of the data, {params.data_end}")
    return Released(paper, spec, targets, report, monthly_returns(report, 0.0), monthly_returns(report))


# ---- the verdicts ----


def _stats(one: Released, params: VerdictParams, scale: float = 1.0) -> StrategyStats:
    return strategy_stats(one.spec, one.gross, monthly_returns(one.report, scale), params)


def _panel(released: list[Released], after_costs: bool) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """Returns by calendar month and paper, and for each window which of them belong to it."""
    tables = [one.net if after_costs else one.gross for one in released]
    first = min(int(table["yyyymm"].min()) for table in tables)
    last = max(int(table["yyyymm"].max()) for table in tables)
    returns = np.zeros((len(month_range(first, last)), len(released)))
    masks = {window: np.zeros(returns.shape, dtype=bool) for window in (IN_SAMPLE, GAP, POST_PUB)}
    for column, (one, table) in enumerate(zip(released, tables)):
        rows = [month_index(month) - month_index(first) for month in table["yyyymm"]]
        returns[rows, column] = table["ret_ls"]
        spec = one.spec
        labels = window_labels(table["yyyymm"], spec.sample_start_year, spec.sample_end_year, spec.publication_year, last)
        for window, mask in masks.items():
            mask[rows, column] = labels == window
    return returns, masks


def _stricter_check(released: list[Released], verdicts: list[Verdict], params: VerdictParams) -> list[dict[str, float]]:
    """The bootstrap's p-values by paper, for the still-works tests and for the decline tests.

    Each family is the one of the luck adjustment. A paper with too few months for the bootstrap cannot pass it.
    """
    returns, masks = _panel(released, after_costs=True)
    own, post = masks[IN_SAMPLE], masks[POST_PUB]

    def enough(mask):
        return mask.sum(axis=0) >= params.bootstrap_min_resampled_months

    settings = (params.newey_west_lags, params.bootstrap_draws, params.bootstrap_mean_block_months,
                params.bootstrap_min_resampled_months, params.bootstrap_seed)  # fmt: skip
    families = (
        (np.isfinite([v.p_still_works for v in verdicts]) & enough(post), romano_wolf_still_works, (post,)),
        (np.isfinite([v.p_decline for v in verdicts]) & enough(own) & enough(post), romano_wolf_decline, (own, post)),
    )
    found = []
    for members, adjust, windows in families:
        p_values = dict.fromkeys((v.paper_id for v in verdicts), 1.0)
        if members.any():
            adjusted = adjust(returns[:, members], *(mask[:, members] for mask in windows), *settings)
            p_values.update(zip((v.paper_id for v, member in zip(verdicts, members) if member), adjusted))
        found.append(p_values)
    return found


def _verdicts(released: list[Released], params: VerdictParams) -> dict[str, Verdict]:
    """Every paper's outcome, all judged together."""
    if not released:
        return {}
    stats = [_stats(one, params) for one in released]
    still, decline = _stricter_check(released, judge(stats, params), params)
    return {verdict.paper_id: verdict for verdict in judge(stats, params, still, decline)}


def _may_be_judged(released: list[Released], params: VerdictParams) -> list[Released]:
    """Leave out the papers that the design judges by a public return series as well (section 12).

    These are a rebuild that misses the bar in the paper's own years, before costs, and a release that
    lost too many early months. No input holds such a series yet.
    """
    for one in released:
        reached = judge([_stats(one, params)], params)[0].outcome != NEVER_WORKED
        if one.report["reproduces"] not in (None, reached):  # None: too few months to say
            raise SiteDataError(f"the release of {one.paper.id} and its own months disagree on whether it reproduces the paper")
    return [one for one in released if one.report["reproduces"] and not one.report["too_thin"]]


# ---- the files ----


def _rounded(value: float | None, decimals: int) -> float | None:
    """A rounded number, never minus zero, or None when there is none."""
    return None if value is None or not math.isfinite(value) else round(float(value), decimals) + 0.0


def _text(value) -> str:
    """A text of a YAML file on one line."""
    return " ".join(str(value).split())


def _links(repository: Path, paper: ListedPaper) -> dict:
    files = {"spec": SPEC, "code": CODE, "review": REVIEW}
    return {name: f"cases/{paper.id}/{file}" if (repository / "cases" / paper.id / file).is_file() else None
            for name, file in files.items()}  # fmt: skip


def _tags(verdict: Verdict) -> list[str]:
    return [
        *(["weaker"] if verdict.reason == "weaker" else []),
        *(["robust"] if verdict.robust else []),
        *([f"leaning_{verdict.leaning}"] if verdict.leaning else []),
    ]


def _windows(one: Released, rules: ReleaseRules, params: VerdictParams) -> dict:
    after = dict(zip(one.net["yyyymm"], one.net["ret_ls"]))
    windows = {}
    for name, months in released_by_window(one.report).items():
        t_name = "t_plain" if name == "own" else "t_robust"  # the 1.96 rule looks at the plain one
        before = one.report["windows"][name]
        net = window_statistics([after[month] for month in months], SEALED, rules, params)
        windows[name] = {
            "first_year": months[0] // 100 if months else None,
            "last_year": months[-1] // 100 if months else None,
            "months": len(months),
            "gross": {"mean": before["mean"], "t_stat": before[t_name]},
            "net": {"mean": net["mean"], "t_stat": net[t_name]},
        }
    return windows


def _comparison(one: Released, rules: ReleaseRules, params: VerdictParams) -> dict:
    own = window_stats(one.spec, one.gross, IN_SAMPLE, params)
    found = compare_with_paper(one.targets, own.mean, own.t_plain, one.spec.sign)
    decimals = rules.source_share_decimals
    ratios = {"mean": _rounded(found.mean_ratio, decimals), "t_stat": _rounded(found.t_ratio, decimals)}
    return {
        "replication": REPLICATION[found.verdict],
        "replication_note": f"{found.reason[0].upper()}{found.reason[1:]}.",
        "paper_ratio": None if set(ratios.values()) == {None} else ratios,
    }


def _retained(verdict: Verdict, windows: dict, rules: ReleaseRules, params: VerdictParams) -> dict | None:
    """The share of the return that was kept. None as well where the return after publication is not shown."""
    if not math.isfinite(verdict.retention) or windows["post"]["net"]["mean"] is None:
        return None
    numbers = {"share": verdict.retention, "low": verdict.retention_low, "high": verdict.retention_high}
    shares = {name: _rounded(value, rules.source_share_decimals) for name, value in numbers.items()}
    return {**shares, "level": params.retention_interval_level}


def _sharpe(one: Released, rules: ReleaseRules, params: VerdictParams) -> float | None:
    """Average over spread, per year. The t-statistic is the same ratio times the root of the number of months."""
    post = window_stats(one.spec, one.net, POST_PUB, params)
    if post.n < rules.min_months_for_statistics:
        return None
    return _rounded(post.t_plain * math.sqrt(12 / post.n), rules.t_decimals_sealed)


def _costs(one: Released, verdict: Verdict, scaled: dict[str, dict[str, Verdict]]) -> dict:
    costs = one.report["costs"]
    other = {name: verdicts[one.paper.id].outcome for name, verdicts in scaled.items()}
    return {
        "kind": STOCK,
        "shares": costs["sources"] and {name: costs["sources"][source] for name, source in SHARES.items()},
        "windows": costs["windows"],
        **{name: {"outcome": outcome, "changes": outcome != verdict.outcome} for name, outcome in other.items()},
    }


def _card(repository: Path, one: Released, verdict: Verdict, scaled, rules: ReleaseRules, params: VerdictParams) -> dict:
    paper, spec, report = one.paper, one.spec, one.report
    first_month = report["series"][0]["month"]
    windows = _windows(one, rules, params)
    return {
        "state": FINISHED,
        "id": paper.id,
        "title": _text(spec.title),
        "authors": list(paper.authors),
        "year": spec.publication_year,
        "journal": paper.journal,
        "kind": paper.kind,
        "category": paper.category,
        "signal": _text(spec.signal_name),
        "rules": [{name: _text(value) for name, value in rule.items()} for rule in spec.rules],
        "ambiguities": [{"question": _text(point["text"]), "choice": _text(point["choice"])} for point in spec.ambiguities],
        "links": _links(repository, paper),
        "outcome": verdict.outcome,
        "tags": _tags(verdict),
        "reason": REASONS[verdict.outcome, verdict.reason],
        "negative_since_publication": verdict.negative_since_publication,
        "evidence": "stock_level",
        "evidence_note": None,
        **_comparison(one, rules, params),
        "windows": windows,
        "retained": _retained(verdict, windows, rules, params),
        "sharpe_post": _sharpe(one, rules, params),
        "series": {
            "first_month": first_month,
            "gross": [row["ret"] for row in report["series"]],
            "cost_blocks": [{"months": block["months"], "cost": block["cost"]} for block in report["costs"]["blocks"]],
        },
        "series_note": None,
        "costs": _costs(one, verdict, scaled),
        "checks": {
            # The vault refuses a release that fails this check. Of the checks on made-up data no record is kept.
            "lookahead": [{"name": "real_data_truncation", "result": "pass"}],
            "thin_months": month_index(first_month) - month_index(spec.sample_start_year * 100 + 1),
            "stocks_long": report["stocks_long"],
            "stocks_short": report["stocks_short"],
        },
    }


def _row(card: dict) -> dict:
    """A card's line on the scoreboard."""
    row = {name: card[name] for name in site_contract.ROW if name in card}
    mean = {name: window["net"]["mean"] for name, window in card["windows"].items()}
    return {**row, "mean": mean, "retained": card["retained"] and card["retained"]["share"]}


def _unfinished(repository: Path, paper: ListedPaper, state: str) -> dict:
    case = repository / "cases" / paper.id
    spec = _spec(case, paper) if (case / SPEC).is_file() else None
    return {
        "id": paper.id,
        "title": None if spec is None else _text(spec.title),
        "authors": list(paper.authors),
        "year": paper.year if spec is None else spec.publication_year,
        "journal": paper.journal,
        "kind": paper.kind,
        "state": state,
        "links": _links(repository, paper),
    }


def _pooled(released: list[Released], rules: ReleaseRules, params: VerdictParams) -> dict | None:
    """The average over papers in each window. The papers are the same before and after costs."""
    if not released:
        return None

    def interval(estimate: Estimate) -> dict | None:
        if not math.isfinite(estimate.value):
            return None
        numbers = {"mean": estimate.value, "low": estimate.low, "high": estimate.high}
        return {name: _rounded(value, rules.return_decimals) for name, value in numbers.items()}

    level, rows = params.retention_interval_level, {}
    for basis, after_costs in (("gross", False), ("net", True)):
        returns, masks = _panel(released, after_costs)
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", "All-NaN", RuntimeWarning)  # a window in which no paper has a month
            found = pooled_decay(returns, masks[IN_SAMPLE], masks[GAP], masks[POST_PUB], params.bootstrap_draws,
                                 params.bootstrap_mean_block_months, params.bootstrap_seed, level)  # fmt: skip
        rows[basis] = {"own": interval(found.in_sample), "gap": interval(found.gap), "post": interval(found.post_pub)}
    papers = {name: int(masks[WINDOW_NAMES[name]].any(axis=0).sum()) for name in WINDOWS}
    return {"level": level, "papers": papers, **rows}


def _as_of(asked: str | None, released: list[Released]) -> str | None:
    """The date the site shows: the one asked for, or that of the latest sealed release."""
    dates = [datetime.fromtimestamp(midnight(one.report["run_id"]), timezone.utc).date() for one in released]
    if asked is None:
        return max(dates).isoformat() if dates else None
    try:
        day = date.fromisoformat(asked)
    except ValueError:
        raise SiteDataError("--as-of must be a day written yyyy-mm-dd") from None
    if day.isoformat() != asked:
        raise SiteDataError("--as-of must be a day written yyyy-mm-dd")
    if dates and day < max(dates):
        raise SiteDataError("--as-of is before the latest release")
    return asked


def _check_releases(repository: Path, papers: list[ListedPaper], rules: ReleaseRules, params: VerdictParams) -> set[str]:
    """The ids with a sealed release, once every file under results/released/ has passed verify-released."""
    problems = released_problems(repository, rules, params)
    if problems:
        kinds = ", ".join(sorted({problem for _, problem in problems}))
        raise SiteDataError(f"{len(problems)} files in results/released fail verify-released: {kinds}")
    sealed = {path.parent.name for path in (repository / RELEASED_FOLDER).glob("*/result.json")}
    strangers = sorted(sealed - {paper.id for paper in papers})
    if strangers:
        raise SiteDataError(f"a release belongs to a paper that is not on the lists: {', '.join(strangers)}")
    return sealed


def build_site_data(repository, as_of: str | None = None, rules=None, params=None) -> dict[str, dict]:
    """Every file of the site's data, by its path below site/data. Raises SiteDataError, and writes nothing."""
    repository = Path(repository)
    rules, params = rules or load_rules(), params or load_params()
    papers = listed_papers(repository)
    sealed = _check_releases(repository, papers, rules, params)
    released = [_released(repository, paper, params) for paper in papers if paper.id in sealed]
    judged = _may_be_judged(released, params)
    verdicts = _verdicts(judged, params)
    scaled = {name: {v.paper_id: v for v in judge([_stats(one, params, scale) for one in judged], params)}
              for name, scale in SCALES.items()}  # fmt: skip

    header = {
        "schema": SCHEMA,
        "fake": False,
        "provisional": len(judged) < PLANNED,
        "uses_wrds": False,
        "protocol_version": params.version,
        "data_through": params.data_end,
    }
    cards = [_card(repository, one, verdicts[one.paper.id], scaled, rules, params) for one in judged]
    with_outcome = {card["id"] for card in cards}
    unfinished = [_unfinished(repository, paper, NEEDS_OUTSIDE_SERIES if paper.id in sealed else _state(repository, paper))
                  for paper in papers if paper.id not in with_outcome]  # fmt: skip
    outcomes = Counter(card["outcome"] for card in cards)
    scoreboard = {
        **header,
        "uses_wrds": bool(cards),
        "as_of": _as_of(as_of, released),
        "totals": {
            "planned": PLANNED,
            "finished": len(cards),
            "outcomes": {outcome: outcomes[outcome] for outcome in LABELS},
            "pooled": _pooled(judged, rules, params),
        },
        "papers": [_row(card) for card in cards],
        "unfinished": [{name: paper[name] for name in site_contract.UNFINISHED_ROW} for paper in unfinished],
    }
    files = {"scoreboard.json": scoreboard}
    files |= {f"papers/{card['id']}.json": {**header, "uses_wrds": True, **card} for card in cards}
    files |= {f"papers/{paper['id']}.json": {**header, **paper} for paper in unfinished}
    _check_contract(files)
    return files


def _check_contract(files: dict[str, dict]) -> None:
    for name, content in files.items():
        shape = site_contract.SCOREBOARD
        if name != "scoreboard.json":
            shape = site_contract.CARD if content["state"] == FINISHED else site_contract.UNFINISHED
        try:
            check_fields(content, shape, name)
        except ContractError as error:
            raise SiteDataError(f"the output does not fit site/DATA.md: {error}") from None


def to_bytes(content: dict) -> bytes:
    """The one way to write a file: the same content always gives the same bytes."""
    return (json.dumps(content, indent=1, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def write_site_data(repository, files: dict[str, dict]) -> None:
    """Write the files, and remove the files of papers that are no longer on the lists."""
    folder = Path(repository) / SITE_FOLDER
    data = {name: to_bytes(content) for name, content in files.items()}
    (folder / "papers").mkdir(parents=True, exist_ok=True)
    for name, content in data.items():
        (folder / name).write_bytes(content)
    for path in (folder / "papers").glob("*.json"):
        if f"papers/{path.name}" not in data:
            path.unlink()


def command(args) -> int:
    """python -m pot site-data"""
    try:
        files = build_site_data(args.repository, args.as_of)
    except SiteDataError as error:
        print(f"site-data: refused, {error}")
        return 1
    write_site_data(args.repository, files)
    board = files["scoreboard.json"]
    for state, count in sorted(Counter(paper["state"] for paper in board["unfinished"]).items()):
        print(f"{state}: {count}")
    print(f"site-data: wrote {len(files)} files, {board['totals']['finished']} of {PLANNED} papers have an outcome")
    return 0
