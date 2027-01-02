import dataclasses
import json
import math
import shutil
import subprocess
import warnings
from pathlib import Path

import numpy as np
import pytest
import yaml
from site_world import PARAMS, REPO, STOCKS, WITH_OUTCOME, listed, make_site_world, write_list
from vault_keys import protect_copied_key

from pot import site_contract, site_data
from pot.battery.run import BatteryReport
from pot.cli import main
from pot.site_market import MARKET_REASONS, SERIES_NOTE
from pot.site_data import REASONS, SiteDataError, build_site_data, listed_papers, to_bytes
from pot.stats.se import series_stats
from pot.stats.verdict import NO_PROFIT_AFTER_COSTS, judge
from pot.trial.check_case import FROZEN, freeze_case
from pot.trial.judge import strategy_stats
from pot.trial.spec import load_spec
from pot.trial.targets import load_targets
from pot.vault.fetch import monthly_returns
from pot.vault.report import from_bytes

QUICK = dataclasses.replace(PARAMS, bootstrap_draws=100)
NODE = shutil.which("node")


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    return make_site_world(tmp_path_factory.mktemp("site"))


@pytest.fixture(scope="module")
def files(made):
    return build_site_data(made.repository, params=QUICK)


@pytest.fixture
def world(made, tmp_path):
    """A copy a test may change."""
    shutil.copytree(made.root, tmp_path, dirs_exist_ok=True)
    protect_copied_key(tmp_path / "vault" / "signing_key")
    return type(made)(tmp_path)


@pytest.fixture
def quick(monkeypatch):
    monkeypatch.setattr(site_data, "load_params", lambda: QUICK)


def build(world, **options):
    return build_site_data(world.repository, params=QUICK, **options)


def card(files, paper):
    return files[f"papers/{paper}.json"]


def refused(world, match, **options):
    with pytest.raises(SiteDataError, match=match):
        build(world, **options)


def verdict_by_hand(world, papers, scale=1.0):
    """The outcomes as the verdict module gives them for these releases."""
    stats = []
    for paper in papers:
        report = from_bytes(world.result(paper).read_bytes())
        spec = load_spec(world.case(paper) / "spec.yaml")
        stats.append(strategy_stats(spec, monthly_returns(report, 0.0), monthly_returns(report, scale), PARAMS))
    return {verdict.paper_id: verdict for verdict in judge(stats, PARAMS)}


# ---- what the files say ----


def test_every_listed_paper_has_a_file_and_a_line(files):
    board = files["scoreboard.json"]
    assert len(files) == 86
    assert [row["id"] for row in board["papers"]] == WITH_OUTCOME
    assert len(board["unfinished"]) == 81
    assert board["totals"]["planned"] == 85 and board["totals"]["finished"] == 4
    assert sum(board["totals"]["outcomes"].values()) == 4


def test_the_outcomes_are_those_of_the_verdict_rules(made, files):
    expected = {"made_costly": "no_profit_after_costs", "made_fading": "faded", "made_lasting": "still_works", "made_recent": "too_early"}
    verdicts = verdict_by_hand(made, WITH_OUTCOME)
    for paper, outcome in expected.items():
        assert card(files, paper)["outcome"] == outcome == verdicts[paper].outcome
        assert card(files, paper)["reason"] == REASONS[outcome, verdicts[paper].reason]
    assert "robust" in card(files, "made_lasting")["tags"]
    shares = card(files, "made_lasting")["costs"]["shares"]
    assert len(set(shares.values())) == 4  # so that no two can be mixed up unseen


def test_half_and_double_cost_judge_all_papers_together(made, files):
    for name, scale in (("half", 0.5), ("double", 2.0)):
        verdicts = verdict_by_hand(made, WITH_OUTCOME, scale)
        for paper in WITH_OUTCOME:
            found = card(files, paper)["costs"][name]
            assert found["outcome"] == verdicts[paper].outcome
            assert found["changes"] == (found["outcome"] != card(files, paper)["outcome"])
    assert card(files, "made_costly")["costs"]["half"]["changes"]


def test_a_card_repeats_the_numbers_of_the_release(made, files):
    for paper in WITH_OUTCOME:
        report, found = from_bytes(made.result(paper).read_bytes()), card(files, paper)
        assert found["series"]["gross"] == [row["ret"] for row in report["series"]]
        assert found["series"]["cost_blocks"] == [{"months": b["months"], "cost": b["cost"]} for b in report["costs"]["blocks"]]
        assert found["costs"]["windows"] == report["costs"]["windows"]
        shares = report["costs"]["sources"]
        assert found["costs"]["shares"] == {"closing_quotes": shares["quotes"], "estimated": shares["estimated"],
                                            "similar_stock": shares["filled"], "rule_of_thumb": shares["table"]}  # fmt: skip
        for name, t_name in (("own", "t_plain"), ("gap", "t_robust"), ("post", "t_robust")):
            window = report["windows"][name]
            assert found["windows"][name]["gross"] == {"mean": window["mean"], "t_stat": window[t_name]}
            assert found["windows"][name]["months"] == window["released_months"]
        assert (found["checks"]["stocks_long"], found["checks"]["stocks_short"]) == (report["stocks_long"], report["stocks_short"])


def test_the_windows_after_costs(files):
    # One thousandth a month is taken off everywhere, and the gap of one year is too short for an average.
    windows = card(files, "made_lasting")["windows"]
    assert (windows["own"]["first_year"], windows["own"]["last_year"], windows["own"]["months"]) == (1965, 1975, 132)
    assert windows["gap"] == {"first_year": 1976, "last_year": 1976, "months": 12,
                              "gross": {"mean": None, "t_stat": None}, "net": {"mean": None, "t_stat": None}}  # fmt: skip
    for name in ("own", "post"):
        assert windows[name]["net"]["mean"] == pytest.approx(windows[name]["gross"]["mean"] - 0.001, abs=1e-4)


def test_each_t_statistic_is_of_the_right_kind(made, files):
    """The paper's own years show the plain one, as the 1.96 rule uses it, and the later windows the robust one."""
    report, windows = from_bytes(made.result("made_lasting").read_bytes()), card(files, "made_lasting")["windows"]
    after = monthly_returns(report)
    for name, kind, months in (("own", "t_plain", after["yyyymm"] <= 197512), ("post", "t_robust", after["yyyymm"] > 197612)):
        assert report["windows"][name]["t_plain"] != report["windows"][name]["t_robust"]
        expected = getattr(series_stats(after["ret_ls"][months].to_numpy(), PARAMS.newey_west_lags), kind)
        assert windows[name]["net"]["t_stat"] == round(expected, 2)
    # The toy case's made-up t-statistic is in its targets file.
    printed = load_targets(made.case("made_lasting") / "targets.yaml", "made_lasting").primary.t_statistic
    own = report["windows"]["own"]["t_plain"]
    assert card(files, "made_lasting")["paper_ratio"]["t_stat"] == pytest.approx(own / printed, abs=0.01)


def replaced(world, paper, **plan):
    """The card of one paper after its release is replaced by another."""
    shutil.rmtree(world.result(paper).parent)
    world.release(paper, 9, **plan)
    return card(build(world), paper)


def test_a_strategy_that_works_but_earns_less_is_weaker(world):
    found = replaced(world, "made_lasting", own=0.02, gap=0.01, post=0.008)
    assert (found["outcome"], found["tags"]) == ("still_works", ["weaker", "robust"])
    assert found["reason"] == REASONS["still_works", "weaker"]


def remade(world, old, new, **plan):
    """The card of a paper whose spec had other years from the start."""
    shutil.rmtree(world.result("made_lasting").parent)
    shutil.rmtree(world.case("made_lasting"))
    world.add_case("made_lasting", freeze=False)
    world.change(world.case("made_lasting") / "spec.yaml", old, new)
    freeze_case(world.case("made_lasting"), lambda case: BatteryReport(()))
    world.release("made_lasting", 9, **plan)
    return card(build(world), "made_lasting")


def test_other_costs_keep_the_adjustment_for_luck(world):
    """Near the line a paper passes when it is judged alone, and not when it is judged with the others."""
    found = replaced(world, "made_lasting", own=0.009, gap=0.0, post=0.00205)
    alone = verdict_by_hand(world, ["made_lasting"], 0.5)["made_lasting"].outcome
    together = verdict_by_hand(world, WITH_OUTCOME, 0.5)["made_lasting"].outcome
    assert found["costs"]["half"]["outcome"] == together != alone


@pytest.mark.parametrize("own, post, leaning", [(0.0055, 0.002, "faded"), (0.005, 0.0033, "still_works")])
def test_an_unclear_record_says_which_way_it_leans(world, own, post, leaning):
    found = remade(world, "publication_year: 1976", "publication_year: 2010", own=own, gap=0.0, post=post)
    assert (found["outcome"], found["tags"]) == ("too_early", [f"leaning_{leaning}"])
    assert found["reason"] == REASONS["too_early", "inconclusive"]
    assert found["year"] == 2010  # the year in the rules, where the list has another


def test_a_share_kept_is_not_shown_without_the_return_it_rests_on(world):
    found = remade(world, "publication_year: 1976", "publication_year: 2024", **STOCKS["made_lasting"])
    assert found["windows"]["post"]["months"] == 12
    assert (found["retained"], found["sharpe_post"], found["windows"]["post"]["net"]["mean"]) == (None, None, None)


def test_too_few_own_months_for_the_stricter_check(world):
    """21 months are enough for the averages and too few for the bootstrap, so a decline cannot be robust."""
    found = remade(world, "end_year: 1975", "end_year: 1966", own=0.03, gap=0.0, post=0.0, thin=3)
    assert found["windows"]["own"]["months"] == 21
    assert (found["outcome"], found["tags"]) == ("faded", [])


def test_the_sharpe_ratio_and_the_share_kept(made, files):
    for paper in WITH_OUTCOME:
        after = monthly_returns(from_bytes(made.result(paper).read_bytes()))
        year = STOCKS[paper].get("year", 1976)
        post = after["ret_ls"][after["yyyymm"] > year * 100 + 12]
        assert card(files, paper)["sharpe_post"] == round(post.mean() / post.std(ddof=1) * math.sqrt(12), 2)
    kept = card(files, "made_lasting")["retained"]
    assert kept["share"] == pytest.approx(10 / 11, abs=0.02)
    assert kept["low"] < kept["share"] < kept["high"]
    assert card(files, "made_costly")["retained"] is None  # it failed a gate


def test_the_comparison_with_the_papers_own_number(files):
    # The toy case's made-up targets are 0.009 a month and a t-statistic of 4.
    for paper, label, ratio in (
        ("made_costly", "matched", 1.11),
        ("made_recent", "approximately_matched", 1.33),
        ("made_fading", "not_matched", 1.56),
    ):
        assert (card(files, paper)["replication"], card(files, paper)["paper_ratio"]["mean"]) == (label, ratio)
        assert card(files, paper)["replication_note"].startswith("Judged on the mean and the t-statistic: ")


def test_months_left_out_at_the_start_are_counted(world):
    world.result("made_lasting").unlink()
    Path(f"{world.result('made_lasting')}.sig").unlink()
    world.release("made_lasting", 9, **STOCKS["made_lasting"], thin=7)
    found = card(build(world), "made_lasting")
    assert found["checks"]["thin_months"] == 7
    assert found["series"]["first_month"] == 196508
    assert card(build(world), "made_fading")["checks"]["thin_months"] == 0


def test_rules_and_links(world):
    (world.case("made_lasting") / "review.md").write_text("# Review\n", encoding="utf-8")
    files = build(world)
    found = card(files, "made_lasting")
    assert [rule["id"] for rule in found["rules"]] == ["R1", "R2"]
    assert found["rules"][0]["text"] == "The signal is the compounded return from month t-11 to month t-1."
    assert found["links"] == {name: f"cases/made_lasting/{file}" for name, file in
                              (("spec", "spec.yaml"), ("code", "signal.py"), ("review", "review.md"))}  # fmt: skip
    assert card(files, "made_fading")["links"]["review"] is None
    assert found["authors"] == ["Example", "Sample", "Invented"]


# ---- papers without an outcome ----


def test_the_states_follow_from_the_files(world):
    world.add_case("filler_000")
    world.add_case("filler_001", freeze=False)
    world.add_case("filler_002", freeze=False)
    (world.case("filler_002") / "signal.py").unlink()
    world.case("filler_003").mkdir()
    (world.case("filler_003") / "paper.yaml").write_text("paper_id: filler_003\n", encoding="utf-8")
    world.result("made_lasting").unlink()
    Path(f"{world.result('made_lasting')}.sig").unlink()
    world.sign(world.result("made_lasting").parent / "checks" / "r-20270201-002.json", refusal("made_lasting", "r-20270201-002"))
    found = {row["id"]: row["state"] for row in build(world)["scoreboard.json"]["unfinished"]}
    states = {"filler_000": "waiting_for_data", "filler_001": "coded", "filler_002": "rules_written", "filler_003": "listed",
              "filler_004": "listed", "made_lasting": "frozen",
              "made_failed": "needs_outside_series", "made_thin": "needs_outside_series"}  # fmt: skip
    assert {name: found[name] for name in states} == states


def refusal(paper, run_id):
    identity = {"schema": "pot.report/1", "status": "refused", "mode": "check", "paper_id": paper, "run_id": run_id}
    return {**identity, "commit": "a" * 40, "wall_sha256": "b" * 64, "rules_version": "draft", "refusal": "too_many_checks"}


def test_a_paper_without_an_outcome_carries_no_result(files):
    for name, content in files.items():
        if name != "scoreboard.json" and content["state"] != "finished":
            assert set(content) == set(site_contract.UNFINISHED)
            numbers = {field for field, value in content.items() if isinstance(value, (int, float)) and not isinstance(value, bool)}
            assert numbers == {"year", "data_through"}


def test_papers_the_rules_judge_by_an_outside_series_get_no_outcome(made, files):
    reports = {paper: from_bytes(made.result(paper).read_bytes()) for paper in ("made_failed", "made_thin")}
    assert reports["made_failed"]["reproduces"] is False and reports["made_thin"]["too_thin"] is True
    for paper in reports:
        assert card(files, paper)["state"] == "needs_outside_series"


def test_labels_are_provisional_until_all_papers_have_an_outcome(world):
    """A paper that has a release but no outcome yet still counts as missing."""
    shutil.rmtree(world.result("made_thin").parent)
    finished = [listed(0, id=paper) for paper in WITH_OUTCOME]
    for waiting, provisional in (([listed(0, id="made_failed")], True), ([], False)):
        write_list(world.repository, finished + waiting)
        files = build(world)
        assert {content["provisional"] for content in files.values()} == {provisional}
        shutil.rmtree(world.result("made_failed").parent, ignore_errors=True)


def test_no_release_at_all(world):
    shutil.rmtree(world.repository / "results")
    board = build(world)["scoreboard.json"]
    assert (board["papers"], board["totals"]["pooled"], board["as_of"], board["uses_wrds"]) == ([], None, None, False)
    assert build(world, as_of="2027-01-01")["scoreboard.json"]["as_of"] == "2027-01-01"


# ---- the pooled lines ----


def test_the_pooled_lines_use_the_same_papers_before_and_after_costs(made, files):
    pooled = files["scoreboard.json"]["totals"]["pooled"]
    assert pooled["papers"] == {"own": 4, "gap": 4, "post": 4}
    for basis, scale in (("gross", 0.0), ("net", 1.0)):
        means = {"own": [], "gap": [], "post": []}
        for paper in WITH_OUTCOME:
            table = monthly_returns(from_bytes(made.result(paper).read_bytes()), scale)
            year = STOCKS[paper].get("year", 1976)
            month = table["yyyymm"]
            means["own"].append(table["ret_ls"][month <= 197512].mean())
            means["gap"].append(table["ret_ls"][(month > 197512) & (month <= year * 100 + 12)].mean())
            means["post"].append(table["ret_ls"][month > year * 100 + 12].mean())
        for name, values in means.items():
            assert pooled[basis][name]["mean"] == round(float(np.mean(values)), 4)
            assert pooled[basis][name]["low"] <= pooled[basis][name]["mean"] <= pooled[basis][name]["high"]


def test_a_window_without_any_month_has_no_average(world):
    shutil.rmtree(world.repository / "results")
    shutil.rmtree(world.case("made_lasting"))
    world.add_case("made_lasting", year=1975)
    world.release("made_lasting", 1, **STOCKS["made_lasting"])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        pooled = build(world)["scoreboard.json"]["totals"]["pooled"]
    assert pooled["papers"] == {"own": 1, "gap": 0, "post": 1}
    assert pooled["gross"]["gap"] is None and pooled["net"]["gap"] is None


# ---- refusals ----


def resign(world, paper, change):
    report = from_bytes(world.result(paper).read_bytes())
    change(report)
    world.sign(world.result(paper), report)


def test_a_release_that_fails_verify_released(world):
    path = world.result("made_lasting")
    path.write_bytes(path.read_bytes().replace(b'"ret": 0.0', b'"ret": 0.1', 1))
    refused(world, "1 files in results/released fail verify-released: not signed")


def test_a_signed_release_whose_numbers_do_not_follow(world):
    resign(world, "made_lasting", lambda report: report["windows"]["post"].update(mean=0.05))
    refused(world, "does not match the case")


def test_a_release_that_contradicts_itself_on_the_papers_own_years(world):
    resign(world, "made_failed", lambda report: report.update(reproduces=True))
    refused(world, "made_failed and its own months disagree")
    resign(world, "made_failed", lambda report: report.update(reproduces=False))
    resign(world, "made_lasting", lambda report: report.update(reproduces=False))
    refused(world, "made_lasting and its own months disagree")


def test_a_release_without_a_frozen_case(world):
    (world.case("made_lasting") / FROZEN).unlink()
    refused(world, "made_lasting has a release, but its case is not frozen")


@pytest.mark.parametrize("file", ["spec.yaml", "signal.py", "targets.yaml"])
def test_a_file_changed_after_the_freeze(world, file):
    with (world.case("made_lasting") / file).open("a", encoding="utf-8") as opened:
        opened.write("# later\n")
    refused(world, f"frozen files of made_lasting do not match: {file} changed")


def test_a_frozen_case_without_a_release_must_match_as_well(world):
    world.add_case("filler_000")
    (world.case("filler_000") / "signal.py").write_text("x = 1\n", encoding="utf-8")
    refused(world, "filler_000 do not match: signal.py changed")


def test_a_release_of_a_paper_that_is_not_listed(world):
    shutil.copytree(world.case("made_lasting"), world.case("filler_900"))  # a reserve
    for file in ("spec.yaml", "targets.yaml"):
        world.change(world.case("filler_900") / file, "paper_id: made_lasting", "paper_id: filler_900")
    world.release("filler_900", 1, **STOCKS["made_lasting"])
    refused(world, "not on the list: filler_900")


def test_a_release_on_older_data(world):
    shutil.rmtree(world.result("made_lasting").parent)
    world.release("made_lasting", 1, **STOCKS["made_lasting"], last=202412)
    refused(world, "made_lasting does not run to the last month")


def test_a_case_that_belongs_elsewhere(world):
    world.add_case("filler_000", like="toy_trend", freeze=False)
    refused(world, "filler_000 is a market case, but stands on the list of stock papers")
    shutil.rmtree(world.case("filler_000"))
    world.add_case("filler_000", freeze=False)
    world.change(world.case("filler_000") / "spec.yaml", "paper_id: filler_000", "paper_id: filler_001")
    refused(world, "paper_id of another paper")
    (world.case("filler_000") / "spec.yaml").write_text("rules: [", encoding="utf-8")
    refused(world, "filler_000/spec.yaml does not load")


def test_a_list_that_does_not_fit_the_scope(world):
    papers = [listed(n) for n in range(85)]
    for wrong, match in (
        (papers[:-1], "holds 84 papers, and protocol/scope.yaml says 85"),
        ([*papers[:-1], papers[0]], "more than once: filler_000"),
        ([*papers[:-1], listed(0, id="../x")], "not allowed: ../x"),
        ([{"id": "filler_000"}], "stock_papers.yaml cannot be read"),
    ):
        write_list(world.repository, wrong, planned=85)
        refused(world, match)


@pytest.mark.parametrize("text", ["papers: 85\n", "list: protocol/lists/other.yaml\npapers: 85\n", "list: [\n", "", None])
def test_a_scope_that_does_not_name_a_known_list(world, text):
    path = world.repository / "protocol" / "scope.yaml"
    path.unlink() if text is None else path.write_text(text, encoding="utf-8")
    refused(world, "protocol/scope.yaml cannot be read")


@pytest.mark.parametrize("day", ["yesterday", "20270301", "2027-02-30"])
def test_the_date_must_be_a_day(made, day):
    refused(made, "yyyy-mm-dd", as_of=day)


def test_the_date_comes_from_the_releases_or_the_argument(made, files):
    assert files["scoreboard.json"]["as_of"] == "2027-02-06"
    assert build(made, as_of="2027-03-01")["scoreboard.json"]["as_of"] == "2027-03-01"
    refused(made, "before the latest result", as_of="2027-02-05")


def test_a_field_the_contract_does_not_name(made, monkeypatch):
    card_of = site_data._card
    monkeypatch.setattr(site_data, "_card", lambda *args: {**card_of(*args), "note": "x"})
    refused(made, r"made_costly.json.note is not in the contract")


def test_fields_are_checked_at_every_depth():
    shape = {"a": None, "b": [{"c": None}]}
    site_contract.check_fields({"a": [1], "b": [{"c": 1}]}, shape, "x")
    site_contract.check_fields({"a": None, "b": None}, shape, "x")
    for value, match in (
        ({"a": 1}, "x.b is missing"),
        ({"a": {"d": 1}, "b": []}, "x.a must be a plain value"),
        ({"a": [[1]], "b": []}, "x.a must be a plain value"),
        ({"a": 1, "b": {}}, "x.b must be a list"),
        ({"a": 1, "b": [1]}, r"x.b\[0\] must be an object"),
        ({"a": 1, "b": [{"c": 1, "d": 2}]}, r"x.b\[0\].d is not in the contract"),
    ):
        with pytest.raises(site_contract.ContractError, match=match):
            site_contract.check_fields(value, shape, "x")


# ---- the command ----


def test_the_command_writes_the_same_bytes_every_time(world, quick, capsys):
    assert main(["site-data", "--repository", str(world.repository)]) == 0
    assert "wrote 86 files, 4 of 85 papers have an outcome" in capsys.readouterr().out
    first = {path.name: path.read_bytes() for path in world.data.rglob("*.json")}
    (world.data / "papers" / "filler_999.json").write_text("{}", encoding="utf-8")  # a paper that left the list
    assert main(["site-data", "--repository", str(world.repository)]) == 0
    assert {path.name: path.read_bytes() for path in world.data.rglob("*.json")} == first
    content = json.loads(first["scoreboard.json"])
    assert to_bytes(content) == first["scoreboard.json"]
    assert list(content) == sorted(content)


def test_a_refusal_changes_no_file(world, quick, capsys):
    assert main(["site-data", "--repository", str(world.repository)]) == 0
    before = {path: path.read_bytes() for path in world.data.rglob("*.json")}
    (world.case("made_lasting") / FROZEN).unlink()
    assert main(["site-data", "--repository", str(world.repository)]) == 1
    assert "site-data: refused, made_lasting" in capsys.readouterr().out
    assert {path: path.read_bytes() for path in world.data.rglob("*.json")} == before


def test_the_command_does_not_read_made_up_data(world, quick):
    """Neither what the site holds already nor the demonstration files change the output."""
    clean = build(world)
    shutil.copytree(REPO / "site" / "demo-data", world.data)
    shutil.copytree(REPO / "site" / "demo-data", world.repository / "site" / "demo-data")
    assert main(["site-data", "--repository", str(world.repository)]) == 0
    written = {path.relative_to(world.data).as_posix(): path.read_bytes() for path in world.data.rglob("*.json")}
    assert written == {name: to_bytes(content) for name, content in clean.items()}
    assert not any(json.loads(data)["fake"] for data in written.values())


# ---- the contract on both sides ----


@pytest.mark.skipif(NODE is None, reason="needs Node, which the site is built with")
def test_the_sites_own_parser_accepts_the_files(world, quick):
    assert main(["site-data", "--repository", str(world.repository)]) == 0
    script = "const { loadSite } = await import(process.argv[1]); const d = loadSite(process.argv[2]); console.log(d.cards.size, d.unfinished.size);"
    loader = (REPO / "site" / "lib" / "load.ts").as_uri()
    command = [NODE, "--input-type=module", "-e", script, loader, str(world.repository / "site")]
    done = subprocess.run(command, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
    assert (done.returncode, done.stdout.split()) == (0, ["4", "81"]), done.stderr


def test_the_demonstration_is_marked_and_uses_the_fixed_phrases():
    """It holds whole-market papers, so it has the phrases such a paper can get and no other."""
    papers = [json.loads(path.read_text(encoding="utf-8")) for path in (REPO / "site" / "demo-data").rglob("*.json")]
    assert len(papers) == 16 and all(paper["fake"] is True for paper in papers)
    phrases = {key: text for key, text in (REASONS | MARKET_REASONS).items() if key[0] != NO_PROFIT_AFTER_COSTS}
    assert {paper["reason"] for paper in papers if "reason" in paper} == set(phrases.values())
    notes = {paper["series_note"] for paper in papers if paper.get("kind") == "market" and "reason" in paper}
    assert notes == {SERIES_NOTE}


def test_every_field_is_described_in_the_document():
    text = (REPO / "site" / "DATA.md").read_text(encoding="utf-8")

    def names(shape):
        shape = shape[0] if isinstance(shape, list) else shape
        return set() if shape is None else set(shape) | {name for part in shape.values() for name in names(part)}

    fields = names(site_contract.SCOREBOARD) | names(site_contract.CARD) | names(site_contract.UNFINISHED)
    assert {name for name in fields if name not in text} == set()
    assert {phrase for phrase in [*REASONS.values(), *MARKET_REASONS.values()] if phrase not in text} == set()


def test_the_site_covers_the_fifteen_market_papers_and_no_other():
    papers = {paper.id: paper for paper in listed_papers(REPO)}
    lists = {name: yaml.safe_load((REPO / f"protocol/lists/{name}_papers.yaml").read_text(encoding="utf-8")) for name in ("market", "stock")}
    assert len(papers) == 15 and {paper.kind for paper in papers.values()} == {"market"}
    assert set(papers) == {row["id"] for row in lists["market"]["papers"]}
    assert not set(papers) & {row["id"] for row in [*lists["market"]["reserves"], *lists["stock"]["papers"]]}
    assert all(paper.authors and paper.category and isinstance(paper.year, int) for paper in papers.values())


def test_the_committed_files_cover_the_same_papers():
    board = json.loads((REPO / "site/data/scoreboard.json").read_text(encoding="utf-8"))
    names = {row["id"] for row in [*board["papers"], *board["unfinished"]]}
    assert names == {paper.id for paper in listed_papers(REPO)} == {path.stem for path in (REPO / "site/data/papers").glob("*.json")}
    assert board["totals"]["planned"] == 15
