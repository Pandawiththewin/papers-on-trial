"""The site's files for whole-market papers, from public records only."""

import json
import math
import shutil
import subprocess

import numpy as np
import pytest

from market_world import CASES, CLOSED, OUTCOMES, REPO, MarketWorld, copy_of
from pot import site_data
from pot.cli import main
from pot.market.record import MIN_BLOCK_YEARS, from_bytes, to_bytes
from pot.site_data import REASONS, SiteDataError, build_site_data
from pot.site_market import MARKET_REASONS

NODE = shutil.which("node")


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    return MarketWorld(tmp_path_factory.mktemp("built")).build()


@pytest.fixture(scope="module")
def judged(built, tmp_path_factory):
    world = copy_of(built, tmp_path_factory.mktemp("judged")).finish().judge()
    shutil.move(world.root / "data", world.root / "moved")  # the site needs no source file and no monthly series
    return world


@pytest.fixture(scope="module")
def files(judged):
    return build_site_data(judged.root)


@pytest.fixture
def whole(judged, tmp_path):
    return copy_of(judged, tmp_path)


def card(files, paper):
    return files[f"papers/{paper}.json"]


def sealed(world, paper):
    return from_bytes((world.records(paper) / "sealed.json").read_bytes())


def test_every_paper_has_its_outcome_and_its_reason(files):
    assert {paper: card(files, paper)["outcome"] for paper in CASES} == OUTCOMES
    assert card(files, "fading1976")["reason"] == REASONS["faded", ""]
    assert card(files, "failing1976")["reason"] == MARKET_REASONS["never_worked", "not_reproduced"]
    assert "outside check" not in card(files, "failing1976")["reason"]
    assert card(files, "fading1976")["tags"] == ["robust", "before_costs"]


def test_a_card_says_whose_returns_it_is_built_on(files):
    for paper in CASES:
        found = card(files, paper)
        assert found["evidence"] == "public_series" and found["uses_wrds"] is False
        assert found["evidence_note"] == "Built on: Ken French's market factor. This project did not compute those returns."
    assert card(files, "lasting1976")["signal"] == "mkt, rf"


def test_no_card_holds_a_month(files):
    for paper in CASES:
        found = card(files, paper)
        assert found["series"] is None and "no permission" in found["series_note"]
        assert all(block["last_year"] - block["first_year"] + 1 >= MIN_BLOCK_YEARS for block in found["blocks"])
    longest = max(len(value) for content in files.values() for value in lists_of_numbers(content))
    assert longest == 0


def lists_of_numbers(value):
    if isinstance(value, dict):
        return [found for part in value.values() for found in lists_of_numbers(part)] or [[]]
    if isinstance(value, list) and value and all(type(item) in (int, float) for item in value):
        return [value]
    return [found for part in value for found in lists_of_numbers(part)] if isinstance(value, list) else []


def test_the_numbers_are_those_of_the_record(judged, files):
    for paper in CASES:
        record, found = sealed(judged, paper), card(files, paper)
        for name, t_name in (("own", "t_plain"), ("gap", "t_robust"), ("post", "t_robust")):
            window, shown = record["windows"][name], found["windows"][name]
            assert shown["gross"] == {"mean": window["mean"] and round(window["mean"], 4), "t_stat": window[t_name] and round(window[t_name], 2)}
            assert (shown["first_year"], shown["last_year"]) == (window["first_month"] // 100, window["last_month"] // 100)
            assert shown["net"] is None
        post = record["windows"]["post"]
        assert found["sharpe_post"] == round(post["t_plain"] * math.sqrt(12 / post["months"]), 2)
        assert found["costs"]["kind"] == "market" and found["costs"]["position_changes"] == post["position_changes"]
        assert found["blocks"] == record["blocks"]
        assert found["paper_ratio"] == {"mean": record["comparison"]["mean_ratio"], "t_stat": record["comparison"]["t_ratio"]}
        assert found["replication"] == "matched" and found["replication_note"].startswith("Judged on")
        assert [check["name"] for check in found["checks"]["lookahead"]] == ["lint", "real_data_truncation", "real_data_poison", "real_data_later_years"]
    assert any(sealed(judged, paper)["windows"]["own"]["t_plain"] != sealed(judged, paper)["windows"]["own"]["t_robust"] for paper in CASES)


def test_the_sharpe_ratio_is_that_of_the_months(judged, files):
    content = json.loads((judged.root / "moved" / "market-series" / "lasting1976.json").read_text())
    post = np.array([value for month, value in zip(content["months"], content["returns"]) if month > 197612])
    assert card(files, "lasting1976")["sharpe_post"] == round(post.mean() / post.std(ddof=1) * math.sqrt(12), 2)


def test_a_paper_that_was_not_tested_stays_in_the_count(files):
    board, closed = files["scoreboard.json"], card(files, CLOSED)
    assert (closed["state"], closed["not_tested_reason"]) == ("not_tested", "A series the paper needs is not free.")
    assert board["totals"]["planned"] == 100 and board["totals"]["finished"] == 4
    assert CLOSED in {row["id"] for row in board["unfinished"]}
    assert {content["not_tested_reason"] for content in files.values() if content.get("state") == "listed"} == {None}


def test_the_scoreboard(judged, files):
    board, joint = files["scoreboard.json"], from_bytes(judged.joint.read_bytes())
    row = next(row for row in board["papers"] if row["id"] == "fading1976")
    assert row["mean"] == {name: window["gross"]["mean"] for name, window in card(files, "fading1976")["windows"].items()}
    assert board["totals"]["pooled"] is None and board["uses_wrds"] is False
    pooled = board["totals"]["pooled_market"]
    assert pooled["papers"] == {"own": 4, "gap": 4, "post": 4}
    assert pooled["gross"]["post"] == {name: round(value, 4) for name, value in joint["pooled"]["post"].items()}
    assert board["as_of"] == joint["ran"]


def test_before_the_papers_are_judged_together(whole, monkeypatch):
    whole.joint.unlink()
    files = build_site_data(whole.root)
    assert files["scoreboard.json"]["totals"]["pooled_market"] is None
    assert card(files, "fading1976")["tags"] == ["before_costs"]  # the stricter check has not been made
    monkeypatch.setattr(site_data, "PLANNED", 5)
    (whole.root / "protocol/lists/stock_papers.yaml").write_text("papers: []\n")
    assert build_site_data(whole.root)["scoreboard.json"]["provisional"] is True


def test_outcomes_are_final_once_all_are_finished_and_judged(whole, monkeypatch):
    monkeypatch.setattr(site_data, "PLANNED", 5)
    (whole.root / "protocol/lists/stock_papers.yaml").write_text("papers: []\n")
    assert build_site_data(whole.root)["scoreboard.json"]["provisional"] is False


def test_a_check_run_alone_shows_no_result(built, tmp_path):
    world = copy_of(built, tmp_path)
    assert card(build_site_data(world.root), "lasting1976")["state"] == "waiting_for_data"
    world.check("lasting1976")
    files = build_site_data(world.root)
    assert card(files, "lasting1976")["state"] == "frozen"
    assert files["scoreboard.json"]["papers"] == [] and files["scoreboard.json"]["as_of"] is None


def test_a_record_that_fails_verify_released(whole):
    path = whole.records("lasting1976") / "sealed.json"
    record = json.loads(path.read_text())
    record["windows"]["own"]["mean"] = 0.02
    path.write_bytes(to_bytes(record))
    with pytest.raises(SiteDataError, match="fail verify-released"):
        build_site_data(whole.root)


@pytest.mark.skipif(NODE is None, reason="needs Node, which the site is built with")
def test_the_sites_own_parser_accepts_the_files(whole):
    assert main(["site-data", "--repository", str(whole.root)]) == 0
    script = "const { loadSite } = await import(process.argv[1]); const d = loadSite(process.argv[2]); console.log(d.cards.size, d.unfinished.size);"
    command = [NODE, "--input-type=module", "-e", script, (REPO / "site" / "lib" / "load.ts").as_uri(), str(whole.root / "site")]
    done = subprocess.run(command, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
    assert (done.returncode, done.stdout.split()) == (0, ["4", "96"]), done.stderr
