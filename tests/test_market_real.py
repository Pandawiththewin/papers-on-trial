"""Real runs of market cases, in a made-up repository with made-up source files."""

import json
import re
import shutil

import numpy as np
import pytest

import public_files as made
from market_world import CASES, CLOSED, NO_BATTERY, OUTCOMES, REPO, MarketWorld, commit, copy_of, public_files
from pot.cli import main
from pot.market import real_commands, realrun, together
from pot.market.data import yyyymm
from pot.market.realrun import RunRefused, block_sums, check_run, record_not_tested, sealed_run
from pot.market.record import PRACTICE_SCHEMA, from_bytes, to_bytes
from pot.market.runner import run_market_case
from pot.market.spec import load_market_spec
from pot.market.together import judge_all, market_problems, market_verdicts, read_market_records
from pot.public.build import case_data
from pot.stats.params import load_params

FAST = 300  # draws of the bootstrap


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    return MarketWorld(tmp_path_factory.mktemp("built")).build()


@pytest.fixture(scope="module")
def finished(built, tmp_path_factory):
    return copy_of(built, tmp_path_factory.mktemp("finished")).finish()


@pytest.fixture(scope="module")
def judged(finished, tmp_path_factory):
    from dataclasses import replace

    world = copy_of(finished, tmp_path_factory.mktemp("judged"))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(together, "load_params", lambda: replace(load_params(), bootstrap_draws=FAST))
        judge_all(world.root)
    commit(world.root)
    return world


@pytest.fixture
def world(built, tmp_path):
    return copy_of(built, tmp_path)


@pytest.fixture
def done(finished, tmp_path):
    return copy_of(finished, tmp_path)


@pytest.fixture
def whole(judged, tmp_path):
    return copy_of(judged, tmp_path)


def change(path, **fields):
    """Change a record the way a careless hand would, in the standard form."""
    record = json.loads(path.read_text())
    for name, value in fields.items():
        *way, last = name.split("__")
        place = record
        for step in way:
            place = place[int(step) if step.isdigit() else step]
        place[last] = value
    path.write_bytes(to_bytes(record))


# ---- when a run refuses ----


def test_nothing_runs_while_the_rules_are_not_frozen(tmp_path):
    world = MarketWorld(tmp_path).build(freeze_rules=False)
    for run in (check_run, sealed_run):
        with pytest.raises(RunRefused, match="not frozen yet"):
            run(world.case("lasting1976"), world.root, battery=NO_BATTERY)
    with pytest.raises(RunRefused, match="not frozen yet"):
        judge_all(world.root)
    with pytest.raises(RunRefused, match="not frozen yet"):
        record_not_tested(CLOSED, "other", "A plain sentence.", world.root)
    assert not (world.root / "results").exists()


def test_the_real_repository_refuses_too(capsys):
    """Until the lead freezes the rules. After that the toy case is not on the list."""
    assert main(["market-run", "cases/toy_trend", "--run", "check"]) == 1
    assert "refused" in capsys.readouterr().out


def refuses(world, words, run=check_run, paper="lasting1976"):
    with pytest.raises(RunRefused, match=words):
        run(world.case(paper), world.root, battery=NO_BATTERY)


def test_a_changed_rule_stops_every_run(world):
    world.write("protocol/rules.yaml", "version: 1.0\nlimit: 1.50\n")
    refuses(world, "without an entry in DEVIATIONS")


def test_a_case_must_be_frozen_unchanged_and_on_the_list(world):
    (world.case("lasting1976") / "frozen.yaml").unlink()
    commit(world.root)
    refuses(world, "case is not frozen")
    code = world.case("fading1976") / "signal.py"
    code.write_text(code.read_text() + "\n# later\n")
    commit(world.root)
    refuses(world, "fails check-case", paper="fading1976")
    shutil.copytree(world.case("recent2018"), world.case("renamed2018"))
    commit(world.root)
    refuses(world, "not on the frozen market list", paper="renamed2018")
    shutil.copytree(world.case("recent2018"), world.root / "elsewhere" / "recent2018")
    with pytest.raises(RunRefused, match="folder cases"):
        check_run(world.root / "elsewhere" / "recent2018", world.root, battery=NO_BATTERY)


def test_a_case_under_another_papers_name_is_refused(world):
    shutil.rmtree(world.case("lasting1976"))
    shutil.copytree(world.case("failing1976"), world.case("lasting1976"))
    commit(world.root)
    refuses(world, "another paper|fails check-case")


def test_the_battery_on_made_up_data_runs_as_well(world):
    from pot.battery.run import BatteryReport, CheckResult

    with pytest.raises(RunRefused, match="look-ahead battery"):
        check_run(world.case("lasting1976"), world.root, battery=lambda case: BatteryReport((CheckResult("poison", "FAIL"),)))


def test_changes_must_be_committed_first(world):
    world.write("pot/code.py", "A = 2\n")
    refuses(world, "commit your changes")


def test_a_changed_or_absent_source_file_stops_the_run(world):
    path = world.root / "data" / "public" / "french_monthly" / "F-F_Research_Data_Factors_CSV.zip"
    path.write_bytes(path.read_bytes() + b"x")
    refuses(world, "changed after it was downloaded")
    path.unlink()
    refuses(world, "not on this computer")


def test_made_up_source_files_never_enter_a_real_run(world):
    shutil.rmtree(world.root / "data" / "public")
    public_files(world.root / "data" / "public", practice=True)
    refuses(world, "made-up source files")


def test_a_look_ahead_on_the_real_data_stops_the_run(world):
    """The average of all years is not known in any one of them."""
    source = "def compute_weights(data):\n    market = data.series('mkt')\n    return (market > market.mean()).astype(float)\n"
    (world.case("lasting1976") / "signal.py").write_text(source, newline="\n")
    world.refreeze("lasting1976")
    refuses(world, "look-ahead checks failed on the real data: truncation, poison")
    assert not world.records("lasting1976").exists()


# ---- the check run ----


def test_a_check_run_sees_the_papers_own_years_only(world, monkeypatch):
    seen = []
    real = realrun.run_market_case
    monkeypatch.setattr(realrun, "run_market_case", lambda case, data: seen.append(data.calendar[-1]) or real(case, data))
    record = world.check("lasting1976")
    assert [date.year for date in seen] == [1975]
    assert record["own"]["first_month"] == 196501 and record["own"]["last_month"] == 197512 and record["own"]["months"] == 132
    assert "windows" not in record and [check["name"] for check in record["lookahead"]] == ["lint", "truncation", "poison"]
    assert not (world.root / "data" / "market-series").exists()


def test_the_numbers_of_a_check_run_are_the_engines(world):
    record = world.check("fading1976")
    spec = load_market_spec(world.case("fading1976") / "spec.yaml")
    monthly = run_market_case(world.case("fading1976"), case_data(spec, world.root / "data" / "public", "1975-12-31").data).monthly
    own = monthly[monthly["yyyymm"] >= 196501]["ret_ls"]
    assert record["own"]["mean"] == pytest.approx(own.mean(), abs=1e-7)
    assert record["own"]["t_plain"] == pytest.approx(own.mean() / (own.std() / np.sqrt(132)), abs=1e-6)
    assert record["comparison"]["verdict"] == "pass" and record["comparison"]["mean_ratio"] == pytest.approx(1.0, abs=0.01)
    assert {(s["source"], s["file"]) for s in record["sources"]} == {("french_daily", "F-F_Research_Data_Factors_daily_CSV.zip")}
    assert record["built_on"] == ["Ken French's market factor"] and record["protocol_version"] == "v1.0"


def test_a_check_run_that_misses_the_paper_does_not_open_the_sealed_run(world):
    world.set_target("lasting1976", 5.0)
    world.refreeze("lasting1976")
    record = world.check("lasting1976")
    assert (record["passed"], record["comparison"]["verdict"]) == (False, "fail")
    refuses(world, "has not passed", sealed_run)


def test_an_approximate_match_passes(world):
    world.set_target("lasting1976", 0.6)
    world.refreeze("lasting1976")
    record = world.check("lasting1976")
    assert (record["passed"], record["comparison"]["verdict"]) == (True, "marginal")


def test_three_check_runs_at_most_then_not_tested(world):
    world.set_target("lasting1976", 5.0)
    world.refreeze("lasting1976")
    for number in (1, 2, 3):
        with pytest.raises(RunRefused, match="has not failed 3"):
            record_not_tested("lasting1976", "checks_failed", "The rebuild missed the paper.", world.root)
        assert world.check("lasting1976")["number"] == number
    refuses(world, "has had its 3 check runs")
    record_not_tested("lasting1976", "checks_failed", "The rebuild missed the paper's number three times.", world.root)
    commit(world.root)
    refuses(world, "is finished")
    assert market_problems(world.root) == []


def test_deleting_a_record_does_not_give_a_run_back(world):
    world.set_target("lasting1976", 5.0)
    world.refreeze("lasting1976")
    world.check("lasting1976")
    (world.records("lasting1976") / "check-1.json").unlink()
    refuses(world, "commit your changes")
    commit(world.root)
    refuses(world, "earlier check run is missing")


def test_a_passed_check_is_not_run_again(world):
    world.check("lasting1976")
    refuses(world, "have passed a check run already")


# ---- the sealed run ----


def test_a_sealed_run_needs_a_passed_check_of_the_same_files(world):
    refuses(world, "has not passed, or there was none", sealed_run)
    world.check("lasting1976")
    case = world.case("lasting1976")
    (case / "signal.py").write_text((case / "signal.py").read_text() + "\n# a later idea\n", newline="\n")
    world.refreeze("lasting1976")
    refuses(world, "changed after the check run", sealed_run)


def test_a_sealed_run_happens_once(done):
    refuses(done, "is finished", sealed_run)
    shutil.rmtree(done.records("lasting1976") / "..", ignore_errors=True)
    commit(done.root)
    refuses(done, "sealed run, and the record of it is missing", sealed_run)


def test_the_sealed_record_covers_every_window_to_the_end_of_the_data(finished):
    record = from_bytes((finished.records("fading1976") / "sealed.json").read_bytes())
    spans = {name: (window["first_month"], window["last_month"], window["months"]) for name, window in record["windows"].items()}
    assert spans == {"own": (196501, 197512, 132), "gap": (197601, 197612, 12), "post": (197701, 202512, 588)}
    assert record["windows"]["gap"]["mean"] is None  # twelve months are too few for an average
    assert record["windows"]["post"]["position_changes"] == 588 * 2
    assert [check["name"] for check in record["lookahead"]] == ["lint", "truncation", "poison", "frozen"]


def test_the_published_sums_are_the_strategy_less_its_benchmark(finished):
    record = from_bytes((finished.records("fading1976") / "sealed.json").read_bytes())
    spec = load_market_spec(finished.case("fading1976") / "spec.yaml")
    periods = run_market_case(finished.case("fading1976"), case_data(spec, finished.root / "data" / "public", "2025-12-31").data).periods
    block = record["blocks"][2]
    inside = (periods.index.year >= block["first_year"]) & (periods.index.year <= block["last_year"])
    assert block["sum"] == pytest.approx((periods["strategy"] - periods["benchmark"])[inside].sum(), abs=1e-4)
    assert block["months"] == len(set(yyyymm(periods.index[inside])))


def test_blocks_are_never_shorter_than_five_years():
    import pandas as pd

    def months(first, last):
        names = [year * 100 + month for year in range(first, last + 1) for month in range(1, 13)]
        return pd.DataFrame({"yyyymm": names, "strategy": 0.02, "benchmark": 0.01})

    assert [(b["first_year"], b["last_year"], b["months"], b["sum"]) for b in block_sums(months(1990, 2002), 1991)] == [
        (1991, 1995, 60, 0.6), (1996, 2002, 84, 0.84)]  # fmt: skip
    assert block_sums(months(2022, 2025), 2000) == [] == block_sums(months(1990, 1995), 2000)


def test_no_public_record_holds_a_return_of_a_month(finished):
    """Neither the strategy's months nor the market's, at any rounding a reader could use."""
    from pot.public.sources import SOURCES
    from pot.public.store import load

    market = load(SOURCES["french_monthly"], finished.root / "data" / "public")[1]["factors"].table["Mkt-RF"]
    numbers = {round(float(text), 4) for path in (finished.root / "results").rglob("*.json") for text in re.findall(r"-?[0-9]+\.[0-9]+", path.read_text())}
    longest = max(len(re.findall(r"-?[0-9]+\.[0-9]+", path.read_text())) for path in (finished.root / "results").rglob("*.json"))
    assert longest < 60 and len(numbers & {round(float(v), 4) for v in market}) < 15
    assert not [name for name in finished.root.rglob("market-series/*") if "data" not in name.parts]


def test_the_monthly_returns_stay_in_a_folder_git_ignores(finished):
    from market_world import git

    path = finished.root / "data" / "market-series" / "lasting1976.json"
    assert len(json.loads(path.read_text())["months"]) > 700
    assert git(finished.root, "check-ignore", "data/market-series/lasting1976.json").strip()
    assert "market-series" not in git(finished.root, "ls-files")


def test_a_strategy_that_trades_too_seldom_is_recorded_as_not_tested(world):
    case = world.case("lasting1976")
    spec = (case / "spec.yaml").read_text().replace("judged: timing", "judged: excess")
    (case / "signal.py").write_text("def compute_weights(data):\n    return data.series('mkt') * 0 + 1.0\n", newline="\n")
    (case / "spec.yaml").write_text(spec, newline="\n")
    world.set_target("lasting1976")
    world.refreeze("lasting1976")
    world.check("lasting1976")
    record = world.seal("lasting1976")
    assert (record["kind"], record["why"]) == ("not_tested", "too_few_changes") and "0 times" in record["reason"]
    assert not (world.root / "data" / "market-series").exists() and market_problems(world.root) == []
    with pytest.raises(RunRefused, match="only a sealed run"):
        record_not_tested("recent2018", "too_few_changes", "It trades too seldom.", world.root)


# ---- practice ----


def test_a_practice_run_is_kept_apart_and_refused_everywhere(world, tmp_path_factory, capsys, monkeypatch):
    monkeypatch.setattr(realrun, "REPOSITORY", world.root)
    folder = tmp_path_factory.mktemp("practice")
    public_files(folder, practice=True)
    with pytest.raises(RunRefused, match="needs made-up"):
        check_run(world.case("lasting1976"), world.root, practice=True)
    record = check_run(world.case("lasting1976"), world.root, folder, practice=True)
    assert (record["schema"], record["protocol_version"], record["commit"]) == (PRACTICE_SCHEMA, "draft", "0" * 40)
    sealed_run(world.case("lasting1976"), world.root, folder, practice=True)
    assert not (world.root / "results").exists()
    practice = world.root / "data" / "practice" / "results" / "released" / "market" / "lasting1976"
    world.records("lasting1976").mkdir(parents=True)
    for name in ("check-1.json", "sealed.json"):
        shutil.copy(practice / name, world.records("lasting1976") / name)
    assert {problem for _, problem in market_problems(world.root)} == {"a practice record"}
    commit(world.root)
    with pytest.raises(RunRefused, match="fail verify-released"):
        judge_all(world.root)
    assert read_market_records(world.root).sealed == {}


# ---- all papers together ----


def test_the_outcomes_of_the_made_up_papers(judged):
    records = read_market_records(judged.root)
    assert {name: verdict.outcome for name, verdict in market_verdicts(records, load_params()).items()} == OUTCOMES
    assert {row["paper_id"]: row["outcome"] for row in records.joint["results"]} == OUTCOMES
    assert [row["file"] for row in records.joint["records"]].count("not_tested.json") == 1
    assert records.joint["pooled"]["papers"] == {"own": 4, "gap": 4, "post": 4}
    assert market_problems(judged.root) == []


def test_every_paper_must_be_finished_first(done):
    (done.records(CLOSED) / "not_tested.json").unlink()
    commit(done.root)
    with pytest.raises(RunRefused, match=f"not finished yet: {CLOSED}"):
        judge_all(done.root)


def test_the_papers_are_judged_together_once(whole):
    with pytest.raises(RunRefused, match="already"):
        judge_all(whole.root)


def test_the_monthly_returns_must_be_those_of_the_sealed_run(done):
    path = done.root / "data" / "market-series" / "lasting1976.json"
    content = json.loads(path.read_text())
    content["returns"][5] += 0.01
    path.write_text(json.dumps(content))
    with pytest.raises(RunRefused, match="not the ones of its sealed run"):
        judge_all(done.root)
    path.unlink()
    with pytest.raises(RunRefused, match="not on this computer"):
        judge_all(done.root)


# ---- verify-released ----


def problems(world):
    return {problem for _, problem in market_problems(world.root)}


def test_verify_released_checks_market_records_and_needs_no_data(whole, capsys):
    shutil.rmtree(whole.root / "data")
    assert main(["verify-released", "--repository", str(whole.root)]) == 0
    change(whole.records("lasting1976") / "sealed.json", windows__own__mean=0.02)
    assert main(["verify-released", "--repository", str(whole.root)]) == 1


@pytest.mark.parametrize(
    "fields, words",
    [
        ({"windows__own__mean": 0.02}, "compares itself with the paper in another way"),
        ({"comparison__mean_ratio": 1.2}, "compares itself with the paper in another way"),
        ({"built_on": ["our own returns"]}, "does not say whose returns"),
        ({"years__publication": 1977}, "has other years than its case|a window holds months of other years"),
        ({"frozen__signal.py": "c" * 64}, "the case has other files than the run had"),
        ({"windows__post__position_changes": 19}, "too few position changes"),
        ({"windows__post__last_month": 202511, "windows__post__months": 587}, "does not run to the last month"),
    ],
)
def test_a_sealed_record_that_was_touched(done, fields, words):
    change(done.records("lasting1976") / "sealed.json", **fields)
    assert any(re.search(words, problem) for problem in problems(done))


def test_records_in_the_wrong_place_or_out_of_order(done):
    folder = done.records("lasting1976")
    (folder / "check-1.json").rename(folder / "check-2.json")
    assert {"in the wrong place", "sealed without a check run of the same files that passed"} <= problems(done)
    (folder / "check-2.json").rename(folder / "check-1.json")
    shutil.copytree(folder, done.records("fading1976"), dirs_exist_ok=True)
    assert "in the wrong place" in problems(done)


def test_strangers_and_contradictions(done):
    (done.records("lasting1976") / "returns.csv").write_text("197001,0.01\n")
    assert problems(done) == {"does not fit the format"}
    (done.records("lasting1976") / "returns.csv").unlink()
    record = json.loads((done.records(CLOSED) / "not_tested.json").read_text())
    (done.records("lasting1976") / "not_tested.json").write_bytes(to_bytes({**record, "paper_id": "lasting1976"}))
    assert problems(done) == {"both tested and not tested"}
    (done.records("lasting1976") / "not_tested.json").unlink()
    change(done.records(CLOSED) / "not_tested.json", why="checks_failed")
    assert problems(done) == {"has not failed 3 check runs"}
    change(done.records(CLOSED) / "not_tested.json", why="data_missing", paper_id="spare1999")
    done.records(CLOSED).rename(done.records("spare1999"))
    assert problems(done) == {"not on the market list"}


def test_a_case_that_changed_after_its_sealed_run(done):
    code = done.case("lasting1976") / "signal.py"
    code.write_text(code.read_text() + "\n# later\n")
    assert problems(done) == {"its case changed after the freeze"}


@pytest.mark.parametrize(
    "fields, words",
    [
        ({"results__0__outcome": "still_works"}, "another outcome"),
        ({"results__2__robust": None}, "another outcome"),
        ({"results__0__decline__by": 0.5}, "other p-values"),
        ({"results__0__paper_id": "zebra1976"}, "once"),
        ({"records__0__sha256": "d" * 64}, "other records"),
        ({"pooled": None}, "average over all papers"),
    ],
)
def test_a_joint_record_that_was_touched(whole, fields, words):
    change(whole.joint, **fields)
    assert any(words in problem for problem in problems(whole))


def test_a_sealed_record_replaced_after_the_joint_step(whole):
    change(whole.records("lasting1976") / "sealed.json", ran="2028-01-01")
    assert problems(whole) == {"rests on other records than the ones here"}


# ---- the commands ----


def test_the_commands_print_what_happened(world, capsys, monkeypatch):
    for module in (realrun, real_commands):
        monkeypatch.setattr(module, "REPOSITORY", world.root)
    for run in (realrun.check_run, realrun.sealed_run):
        monkeypatch.setitem(real_commands.CASE_RUNS, "check" if run is realrun.check_run else "sealed",
                            lambda case, run=run, **more: run(case, world.root, **{**more, "battery": NO_BATTERY}))  # fmt: skip
    case = str(world.case("lasting1976"))
    assert main(["market-run", case, "--run", "sealed"]) == 1
    assert "refused, the last check run has not passed" in capsys.readouterr().out
    assert main(["market-run", case, "--run", "check"]) == 0
    out = capsys.readouterr().out
    assert "source french_monthly/F-F_Research_Data_Factors_CSV.zip: the copy downloaded" in out
    assert "market-run: check run 1 of 3 passed" in out and "post:" not in out and "built on: Ken French's market factor" in out
    commit(world.root)
    assert main(["market-run", case, "--run", "sealed"]) == 0
    assert "post: months=588" in capsys.readouterr().out


def test_the_toy_cases_declare_only_series_that_exist():
    from pot.public.build import sources_of

    for paper in ("toy_trend", "toy_turn_of_month", "toy_stock_bond"):
        assert sources_of(load_market_spec(REPO / "cases" / paper / "spec.yaml"))
    assert set(CASES) == set(OUTCOMES) and made.START < 1965
