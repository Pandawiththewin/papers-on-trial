"""A made-up repository in which real runs of market cases go the way they will: frozen rules, frozen cases, git, and files.

The source files are made up, but they are marked as downloads, because only such files are let into a real run.
"""

import shutil
import subprocess
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

import public_files as made
from pot.battery.run import BatteryReport
from pot.market import together
from pot.market.realrun import check_run, record_not_tested, sealed_run
from pot.market.runner import run_market_case
from pot.market.spec import load_market_spec
from pot.protocol.freeze_set import PARTS, SET_FILE
from pot.protocol.frozen import freeze
from pot.public.build import case_data
from pot.public.sources import SOURCES
from pot.public.store import keep
from pot.stats.params import load_params
from pot.stats.windows import IN_SAMPLE
from pot.synth.market import make_market
from pot.trial.check_case import freeze_case
from pot.trial.judge import window_stats

REPO = Path(__file__).resolve().parents[1]
RULE_FILE, LIST = "protocol/rules.yaml", "protocol/lists/market_papers.yaml"
# id: the toy case it is a copy of, and what is changed in its spec
CASES = {
    "lasting1976": ("toy_trend", {}),
    "fading1976": ("toy_turn_of_month", {}),
    "recent2018": ("toy_turn_of_month", {"publication_year: 1976": "publication_year: 2018"}),
    "failing1976": ("toy_trend", {"sign: 1": "sign: -1"}),
}
CLOSED = "closed1990"
OUTCOMES = {"lasting1976": "still_works", "fading1976": "faded", "recent2018": "too_early", "failing1976": "never_worked"}
NO_BATTERY = lambda case: BatteryReport(())  # noqa: E731


def git(root, *words):
    who = ["-c", "user.name=Nobody", "-c", "user.email=nobody@example.invalid", "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false"]
    return subprocess.run(["git", "-C", str(root), *who, *words], check=True, capture_output=True, text=True).stdout


def commit(root, words="A step"):
    git(root, "add", "-A")
    git(root, "commit", "-q", "--allow-empty", "-m", words)


def listed(paper: str, **more) -> dict:
    return {"id": paper, "authors": "Example and Sample", "year": 1976, "journal": "JX", "main_signal": "A", "flags": [], "family": "trend", **more}


def public_files(folder, practice: bool = False) -> None:
    """Monthly returns with a trend that lasts, and daily ones with a turn-of-the-month effect that stops in 1975."""
    monthly = make_market(3, made.START, made.END, "monthly", "trend").series("mkt")
    daily = make_market(4, made.START, made.END, "daily", "turn_of_month", effect_until=1975).series("mkt")
    for source, frequency, market in (("french_monthly", "monthly", monthly), ("french_daily", "daily", daily)):
        ((file, address),) = SOURCES[source].files
        keep(folder, source, file, address, made.factor_file(frequency, market=market.to_numpy() * 100), practice)


class MarketWorld:
    def __init__(self, root: Path):
        self.root = root

    def case(self, paper: str) -> Path:
        return self.root / "cases" / paper

    def records(self, paper: str) -> Path:
        return self.root / "results" / "released" / "market" / paper

    @property
    def joint(self) -> Path:
        return self.records("all.json")

    def write(self, file: str, text: str) -> None:
        (self.root / file).parent.mkdir(parents=True, exist_ok=True)
        (self.root / file).write_text(text, encoding="utf-8", newline="\n")

    def build(self, freeze_rules: bool = True) -> "MarketWorld":
        self.write(".gitignore", "/data/\n__pycache__/\n")
        self.write(RULE_FILE, "version: '1.0'\nlimit: 1.96\n")
        self.write("protocol/scope.yaml", f"version: '1.0'\npapers: {len(CASES) + 1}\n")
        self.write("pot/code.py", "A = 1\n")
        self.write("protocol/disclosure.md", "# Disclosure\n\nStatus: final.\n\n## Seen early\n\nTwo tables.\n")
        papers = {"status": "final", "papers": [listed(paper) for paper in (*CASES, CLOSED)], "reserves": [listed("spare1999")]}
        self.write(LIST, yaml.safe_dump(papers))
        # Not part of the freeze. The site counts both lists.
        stock = {"status": "final", "papers": [listed(f"filler_{number:03d}") for number in range(95)], "reserves": [listed("spare2000")]}
        self.write("protocol/lists/stock_papers.yaml", yaml.safe_dump(stock))
        shutil.copy(REPO / "DEVIATIONS.md", self.root)
        parts = {name: {"why": "Because.", "files": [RULE_FILE]} for name in PARTS}
        parts["scope"]["files"] = ["protocol/scope.yaml"]
        parts["market_list"]["files"] = [LIST]
        parts["disclosure"]["files"] = ["protocol/disclosure.md"]
        rules = {"version": "1.0", "parts": parts, "disclosure_must_have": ["Seen early"],
                 "calibration": {"why": "Because.", "keys": [{"file": RULE_FILE, "keys": ["limit"]}]}}  # fmt: skip
        self.write(SET_FILE, yaml.safe_dump(rules, sort_keys=False))
        public_files(self.root / "data" / "public")
        for paper in CASES:
            self.add_case(paper)
        if freeze_rules:
            freeze(self.root, "v1.0")
        git(self.root, "init", "-q")
        commit(self.root)
        return self

    def add_case(self, paper: str) -> None:
        like, changes = CASES[paper]
        case = self.case(paper)
        shutil.copytree(REPO / "cases" / like, case, ignore=shutil.ignore_patterns("__pycache__"))
        text = (case / "spec.yaml").read_text(encoding="utf-8").replace(f"paper_id: {like}", f"paper_id: {paper}")
        for old, new in changes.items():
            assert old in text
            text = text.replace(old, new)
        (case / "spec.yaml").write_text(text, encoding="utf-8", newline="\n")
        self.set_target(paper)
        freeze_case(case, NO_BATTERY)

    def set_target(self, paper: str, factor: float = 1.0) -> None:
        """The made-up paper reports what the strategy made in the made-up files, times a factor."""
        case, params = self.case(paper), load_params()
        spec = load_market_spec(case / "spec.yaml")
        run = run_market_case(case, case_data(spec, self.root / "data" / "public", f"{spec.sample_end_year}-12-31").data)
        own = window_stats(spec, run.monthly, IN_SAMPLE, params)
        raw = yaml.safe_load((case / "targets.yaml").read_text(encoding="utf-8"))
        raw["paper_id"] = paper
        claim = next(claim for claim in raw["claims"] if claim["id"] == raw["primary"])
        claim.update(value=round(own.mean * factor, 6), t_statistic=round(own.t_plain * factor, 2), unit="monthly_return", matches_spec="exact")
        raw["evidence"] = "portfolio"
        (case / "targets.yaml").write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf-8", newline="\n")

    def refreeze(self, paper: str) -> None:
        (self.case(paper) / "frozen.yaml").unlink()
        freeze_case(self.case(paper), NO_BATTERY)
        commit(self.root)

    def check(self, paper: str) -> dict:
        record = check_run(self.case(paper), self.root, battery=NO_BATTERY)
        commit(self.root)
        return record

    def seal(self, paper: str) -> dict:
        record = sealed_run(self.case(paper), self.root, battery=NO_BATTERY)
        commit(self.root)
        return record

    def finish(self) -> "MarketWorld":
        """Every listed paper to its end."""
        for paper in CASES:
            assert self.check(paper)["passed"]
            self.seal(paper)
        record_not_tested(CLOSED, "data_missing", "A series the paper needs is not free.", self.root)
        commit(self.root)
        return self

    def judge(self) -> "MarketWorld":
        """All papers together, with few draws of the bootstrap."""
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(together, "load_params", lambda: replace(load_params(), bootstrap_draws=300))
            together.judge_all(self.root)
        commit(self.root)
        return self


def copy_of(world: MarketWorld, root: Path) -> MarketWorld:
    shutil.copytree(world.root, root, dirs_exist_ok=True)
    return MarketWorld(root)
