"""A made-up repository for the site's exporter: 85 listed stock papers, a few frozen cases and their sealed releases.

Version 1 covers the market list (tests/test_site_market.py). Here the scope names the stock list, so that the part of
the exporter that handles stock papers stays tested.

The releases go the way real ones do: the release gate builds them, a throwaway key signs them, and
pot.vault.fetch checks them and copies them into results/released/. All numbers are random.
"""

import shutil
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import yaml
from vault_engine import engine_tables, even_costs
from vault_keys import make_key

from pot.battery.run import BatteryReport
from pot.data.months import month_range
from pot.stats.params import load_params
from pot.trial.check_case import freeze_case
from pot.trial.spec import load_spec
from pot.vault.fetch import COPIED, fetch
from pot.vault.release import RunIdentity, build_release
from pot.vault.report import to_bytes
from pot.vault.rules import load_rules
from pot.vault.sign import sign_file

REPO = Path(__file__).resolve().parents[1]
RULES, PARAMS = load_rules(), load_params()
# Invented averages of the three windows, before costs: own years 1965 to 1975, gap 1976, after publication from 1977.
STOCKS = {
    "made_lasting": {"own": 0.012, "gap": 0.011, "post": 0.011, "linked": True, "mixed": True},
    "made_fading": {"own": 0.014, "gap": 0.004, "post": 0.0},
    "made_costly": {"own": 0.010, "gap": 0.0, "post": 0.0, "cost": 0.0085},
    "made_recent": {"own": 0.012, "gap": 0.006, "post": 0.006, "year": 2018},
    "made_failed": {"own": 0.0, "gap": 0.0, "post": 0.0},
    "made_thin": {"own": 0.015, "gap": 0.010, "post": 0.010, "thin": 30},
}
WITH_OUTCOME = ["made_costly", "made_fading", "made_lasting", "made_recent"]


def listed(number: int, **change) -> dict:
    return {"id": f"filler_{number:03d}", "authors": "Example, Sample, and Invented", "year": 1990, "journal": "JX", **change}


def write_list(repository: Path, papers: list[dict], planned: int | None = None) -> None:
    """The list of stock papers and the scope that names it."""
    file = "protocol/lists/stock_papers.yaml"
    (repository / file).parent.mkdir(parents=True, exist_ok=True)
    (repository / file).write_text(yaml.safe_dump({"papers": papers, "reserves": [listed(900)]}), encoding="utf-8")
    scope = {"list": file, "papers": len(papers) if planned is None else planned}
    (repository / "protocol" / "scope.yaml").write_text(yaml.safe_dump(scope), encoding="utf-8")


@dataclass
class SiteWorld:
    root: Path

    @property
    def repository(self) -> Path:
        return self.root / "repository"

    @property
    def data(self) -> Path:
        return self.repository / "site" / "data"

    def case(self, paper: str) -> Path:
        return self.repository / "cases" / paper

    def result(self, paper: str) -> Path:
        return self.repository / "results" / "released" / paper / "result.json"

    def add_case(self, paper: str, like: str = "toy_momentum", year: int | None = None, freeze: bool = True) -> None:
        shutil.copytree(REPO / "cases" / like, self.case(paper), ignore=shutil.ignore_patterns("__pycache__"))
        for file in ("spec.yaml", "targets.yaml"):
            self.change(self.case(paper) / file, f"paper_id: {like}", f"paper_id: {paper}")
        if year is not None:
            self.change(self.case(paper) / "spec.yaml", "publication_year: 1976", f"publication_year: {year}")
        if freeze:
            freeze_case(self.case(paper), lambda case: BatteryReport(()))

    @staticmethod
    def change(path: Path, old: str, new: str) -> None:
        text = path.read_text(encoding="utf-8")
        assert old in text
        path.write_text(text.replace(old, new), encoding="utf-8", newline="\n")

    def report(self, paper: str, number: int = 1, **plan) -> dict:
        """The sealed report the release gate builds from made-up months."""
        spec = load_spec(self.case(paper) / "spec.yaml")
        rng = np.random.default_rng(number)
        months = month_range(196501, plan.get("last", PARAMS.data_end))
        noise = rng.normal(0.0, 0.02, len(months))
        if plan.get("linked"):  # each month leans on the three before, so the two kinds of t-statistic differ
            noise = sum(np.roll(noise, lag) for lag in range(4)) / 2
        mean = [plan["own"] if month < 197600 else plan["gap" if month // 100 <= spec.publication_year else "post"] for month in months]
        returns = dict(zip(months, noise + mean))
        published = spec.publication_year * 100 + 12
        for first, last in ((196501, 197512), (197601, published), (published + 1, 999999)):  # each gets exactly its average
            inside = [month for month in months if first <= month <= last]
            if not inside:
                continue
            off = np.mean([noise[months.index(month)] for month in inside])
            returns |= {month: returns[month] - off for month in inside}
        sides = {month: ([1.0] * (19 if place < plan.get("thin", 0) else 25), [1.0] * 60) for place, month in enumerate(months)}
        monthly, holdings = engine_tables(sides, returns)
        cost = plan.get("cost", 0.001)  # a month
        charged = even_costs(monthly, holdings, trade=0.02, half_spread=cost / (0.02 * 85))
        if plan.get("mixed"):  # three sources of half-spreads, with different shares
            charged.source.iloc[:, 40:65] = "estimated"
            charged.source.iloc[:, 65:] = "filled"
        who = RunIdentity(paper, f"r-202702{number:02d}-001", "a" * 40, "b" * 64, "sealed")
        return build_release(spec, monthly, holdings, who, RULES, PARAMS, months[-1], charged).report

    def sign(self, path: Path, report: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(to_bytes(report))
        sign_file(path, self.root / "vault" / "signing_key")

    def release(self, paper: str, number: int = 1, **plan) -> None:
        """Build, sign and fetch one sealed release."""
        outbox = self.root / "outbox"
        shutil.rmtree(outbox, ignore_errors=True)
        self.sign(outbox / "report.json", self.report(paper, number, **plan))
        assert [outcome.status for outcome in fetch(outbox, self.repository)] == [COPIED]


def make_site_world(root: Path) -> SiteWorld:
    world = SiteWorld(root)
    _, signers = make_key(root / "vault")
    stock = [listed(0, id=paper, year=plan.get("year", 1976)) for paper, plan in STOCKS.items()]
    stock += [listed(number) for number in range(85 - len(stock))]
    write_list(world.repository, stock)
    shutil.copy(signers, world.repository / "protocol" / "release_signers")
    for number, (paper, plan) in enumerate(STOCKS.items(), start=1):
        world.add_case(paper, year=plan.get("year"))
        world.release(paper, number, **plan)
    return world
