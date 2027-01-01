import re
import threading
import time
from datetime import datetime, timezone

import pandas as pd
import pytest

from pot.battery import separate
from pot.synth.world import make_world
from pot.trial.runner import run_case
from pot.vault.ledger import Ledger
from pot.vault.report import from_bytes
from pot.vault.run import (
    EXIT_ERROR_REPORT,
    EXIT_NOT_CLEAN,
    EXIT_NOTHING_LEFT,
    EXIT_REFUSED,
    EXIT_RELEASED,
    EXIT_SCAN_FINDING,
    RunConfig,
    run_vault,
    sweep_outbox,
    wait_for_step,
)


@pytest.fixture
def world(world_copy, tmp_path):
    return world_copy("fresh", tmp_path)


@pytest.fixture
def checked(world_copy, tmp_path):
    """After one released check run, number 1."""
    return world_copy("check", tmp_path)


def only_report(world):
    (path,) = world.outbox.glob("*.json")
    return from_bytes(path.read_bytes())


def report_of(world, number):
    return from_bytes((world.outbox / f"r-20270203-{number:03d}.json").read_bytes())


def test_a_check_run_releases_the_own_years(world):
    world.set_rule("lookahead_cuts", 3)
    assert world.run("check") == EXIT_RELEASED
    report = only_report(world)
    own = report["windows"]["own"]
    assert (report["status"], own["calendar_months"], own["released_months"]) == ("released", 132, 132)
    assert report["reproduces"] is True
    assert world.leaks() == []
    # The numbers are the engine's own, apart from the rounding of the fake file.
    direct = run_case("cases/toy_momentum", make_world(seed=1, n_stocks=250, n_months=160, premium_sd=0.02))
    direct = direct[direct["yyyymm"].between(196501, 197512)]
    assert abs(own["mean"] - direct["ret_ls"].mean()) < 0.0002


def test_the_outbox_shows_the_day_and_not_the_time(world):
    """Before: a run that took longer for a larger value gave it away in the file's time."""
    assert world.run("check") == EXIT_RELEASED
    midnight = datetime(2027, 2, 3, tzinfo=timezone.utc).timestamp()
    for path in (*world.outbox.iterdir(), world.outbox):
        assert path.stat().st_mtime == midnight
        assert path == world.outbox or path.stat().st_atime == midnight


def test_nothing_is_written_outside_before_a_whole_step(checked):
    """Before: the journal of the outbox's disk showed to the millisecond when the report was ready."""
    world = checked
    seen = []

    def watch():
        while not (world.outbox / "r-20270203-002.json").exists():
            seen.append((time.time(), sorted(path.name for path in world.outbox.iterdir()), world.outbox.stat().st_mtime))
            time.sleep(0.02)

    started = time.time()
    assert world.stage(number=2) == EXIT_RELEASED
    assert (world.work(2) / "staged" / "r-20270203-002.json").exists()
    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    (world.outbox / "rows.csv").write_text("x", encoding="utf-8")  # must not be moved early either
    before, changed = sorted(path.name for path in world.outbox.iterdir()), world.outbox.stat().st_mtime
    step = 4.0
    assert world.send([2], started, step) == EXIT_SCAN_FINDING
    watcher.join(10)
    quiet = [moment for moment, names, modified in seen if names == before and modified == changed]
    steps = (max(quiet) - started) / step
    assert abs(steps - round(steps)) < 0.1 and round(steps) >= 1


@pytest.mark.parametrize("passed,waits", [(0.0, 60.0), (0.5, 59.5), (59.0, 1.0), (60.0, 0.0), (61.0, 59.0), (-5.0, 65.0)])
def test_the_wait_ends_on_a_whole_step(passed, waits):
    now = [1000.0 + passed]

    def sleep(seconds):
        assert 0 < seconds <= 1
        now[0] += seconds

    wait_for_step(1000.0, 60.0, clock=lambda: now[0], sleep=sleep)
    assert now[0] - (1000.0 + passed) == pytest.approx(waits)


def test_only_signed_reports_leave_the_vault(world):
    started = time.time()
    assert world.stage(number=1) == EXIT_RELEASED
    assert world.stage(number=2) == EXIT_RELEASED
    staged = world.work(2) / "staged" / "r-20270203-002.json"
    staged.write_bytes(staged.read_bytes().replace(b"own", b"gap"))
    (world.work(1) / "staged" / "rows.json").write_text("{}", encoding="utf-8")
    assert not world.outbox.exists()
    assert world.send([1, 2], started) == EXIT_SCAN_FINDING
    assert sorted(path.name for path in world.outbox.iterdir()) == ["r-20270203-001.json", "r-20270203-001.json.sig"]


def test_a_check_run_never_sees_data_after_the_sample(world):
    world.set_signal("return data.wide('mthret') * (1.0 if len(data.months) == 156 else None)")
    # 196301 to 197512 is 156 months; the file goes on to 197604. Any other length would be an error.
    world.set_rule("lookahead_cuts", 0)
    assert world.run("check") == EXIT_RELEASED


def test_a_sealed_run_releases_the_series_once(checked):
    world = checked
    assert world.run("sealed", 2) == EXIT_RELEASED
    sealed = report_of(world, 2)
    assert sealed["series"][0]["month"] == 196501
    assert sealed["windows"]["own"]["mean"] == report_of(world, 1)["windows"]["own"]["mean"]
    first = (world.outbox / "r-20270203-002.json").read_bytes()
    # Asking again gives the same file, even if the code has changed since. A check is refused.
    for name in ("r-20270203-002.json", "r-20270203-002.json.sig"):
        (world.outbox / name).unlink()
    world.set_signal("return data.wide('mthret')")
    assert world.run("sealed", 3) == EXIT_RELEASED
    assert (world.outbox / "r-20270203-002.json").read_bytes() == first
    assert not (world.outbox / "r-20270203-003.json").exists()
    assert world.run("check", 4) == EXIT_REFUSED
    assert report_of(world, 4)["refusal"] == "already_sealed"


def largest_companys_return(rest):
    """Code in which one stock's return decides something about every stock. The lint does not see it."""
    return (
        "ret = data.wide('mthret')\n    size = data.wide('mthprc') * data.wide('shrout')\n    "
        f"spy = ret.where(size.eq(size.T.max(), axis=0)).T.sum()\n    return {rest}"
    )


BAD_SIGNALS = {
    "months left out": (
        "y = data.wide('shrout').copy()\n    y.iloc[40:43] = float('nan')\n    "
        "y.iloc[60:62] = y.iloc[60:62].where(y < 45000)\n    return y"
    ),
    "one turns all": largest_companys_return("ret.rolling(6).sum().mul((spy > 0) * 2 - 1, axis=0)"),
    "one blanks a month": largest_companys_return("ret.rolling(6).sum()[spy > -0.05]"),
}


@pytest.fixture(scope="module")
def refused(at_once, world_copy, tmp_path_factory):
    cases = [(name, mode) for name in BAD_SIGNALS for mode in ("check", "sealed")]
    worlds = {case: world_copy("fresh", tmp_path_factory.mktemp("bad")) for case in cases}

    def work(case):
        worlds[case].set_signal(BAD_SIGNALS[case[0]])
        return worlds[case], worlds[case].run(case[1])

    return at_once(work, cases)


@pytest.mark.parametrize("mode", ["check", "sealed"])
def test_months_left_out_on_purpose_release_nothing(refused, mode):
    """Before: the counts of empty and thin months, and the list of released months, spelled out returns."""
    world, code = refused["months left out", mode]
    assert code == EXIT_REFUSED
    assert only_report(world)["refusal"] == "interior_gap"
    log = (world.work() / "months.log").read_text(encoding="utf-8").splitlines()
    assert [line.split()[1] for line in log[:-1]] == ["empty"] * 3 + ["few_stocks"] * 2


def test_a_late_start_is_allowed_and_rounded(world):
    world.set_signal("y = data.wide('shrout').copy()\n    y.iloc[:30] = float('nan')\n    return y")
    assert world.run("check", 1) == EXIT_RELEASED  # the first seven months of the sample have no return
    own = report_of(world, 1)["windows"]["own"]
    assert (own["released_months"], own["leading_months"]) == (120, 12)
    assert world.run("sealed", 2) == EXIT_RELEASED
    assert report_of(world, 2)["series"][0]["month"] == 196508


def test_too_many_checks_are_refused(checked):
    world = checked
    world.set_rule("max_check_releases", 1)
    assert world.run("check", 2) == EXIT_REFUSED
    assert report_of(world, 2)["refusal"] == "too_many_checks"


LOG_A_START = "print('the code ran')\n    "


def test_every_run_counts_whatever_its_outcome(world):
    world.set_rule("max_runs_per_paper", 4)
    world.set_signal("raise ValueError")
    assert world.run("check", 1) == EXIT_ERROR_REPORT
    world.set_signal("x = data.wide('mthret')\n    return x - x.mean()")
    assert world.run("check", 2) == EXIT_REFUSED
    world.set_signal("raise ValueError", "import os")
    assert world.run("check", 3) == EXIT_REFUSED  # the lint
    world.set_signal(LOG_A_START + "return data.wide('mthret')")
    assert world.run("check", 4) == EXIT_RELEASED
    for number, mode in ((5, "check"), (6, "sealed")):
        assert world.run(mode, number) == EXIT_REFUSED
        assert report_of(world, number)["refusal"] == "too_many_runs"
        assert not (world.work(number) / "signal.log").exists()  # the paper's code was not even started
    assert (world.work(4) / "signal.log").exists()


def test_a_run_is_on_record_before_the_papers_code_starts(world):
    world.set_signal("while True:\n        pass")
    world.set_rule("child_timeout_minutes", 0.05)
    ledger = Ledger(world.vault / "gate" / "ledger")
    seen = []

    def watch():
        while not (world.work() / "signal.log").exists():
            time.sleep(0.05)
        seen.append(ledger.runs("toy_momentum"))

    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    assert world.run() == EXIT_ERROR_REPORT
    watcher.join(10)
    assert seen == [["r-20270203-001"]]


def test_a_sealed_report_can_be_sent_again_after_the_last_run(world_copy, tmp_path):
    world = world_copy("sealed", tmp_path)
    world.set_rule("max_runs_per_paper", 1)
    assert world.run("sealed", 2) == EXIT_RELEASED
    assert [path.name for path in world.outbox.glob("*.json")] == ["r-20270203-001.json"]


def test_the_papers_code_cannot_choose_what_an_error_report_says(world):
    """Before: raise [KeyError, ValueError, ...][digit] gave away one digit of one return per run."""
    errors = []
    for number, name in enumerate(("KeyError", "ValueError", "MemoryError", "SystemExit"), start=1):
        world.set_signal(f"helper_{number}()\n\n\ndef helper_{number}():\n    raise {name}('x')")
        assert world.run("check", number) == EXIT_ERROR_REPORT
        errors.append(report_of(world, number)["error"])
    assert errors == [{"stage": "signal", "error_class": "failed_after_paper_code"}] * 4


def test_code_the_lint_refuses_never_runs(world):
    world.set_signal("raise ValueError", "import os")
    assert world.run() == EXIT_REFUSED
    assert only_report(world)["refusal"] == "case_code_rejected"


def test_a_signal_that_uses_the_whole_sample_is_refused(world):
    world.set_signal("x = data.wide('mthret')\n    return x - x.mean()")
    assert world.run() == EXIT_REFUSED
    assert only_report(world)["refusal"] == "lookahead_failed"


@pytest.mark.parametrize("mode", ["check", "sealed"])
@pytest.mark.parametrize("name", ["one turns all", "one blanks a month"])
def test_one_stock_that_steers_the_others_is_refused(refused, name, mode):
    """Before: the signs of a sealed series spelled out one stock's returns."""
    world, code = refused[name, mode]
    assert code == EXIT_REFUSED
    assert only_report(world)["refusal"] == "not_stock_by_stock"


def test_all_the_random_halves_are_run(world):
    world.set_rule("separation_halves", 3)
    assert world.run() == EXIT_RELEASED
    halves = sorted(path.name for path in world.work().glob("half*.log"))
    assert halves == [f"half{number}.log" for number in range(1, 7)]
    assert list(world.work().glob("*_panel.npz")) == []


@pytest.mark.parametrize("ending", ["raise ValueError", "while True: pass"], ids=["error", "endless"])
def test_a_run_on_half_the_stocks_that_ends_differently_is_refused_with_the_same_word(world, ending):
    world.set_rule("lookahead_cuts", 0)
    world.set_rule("child_timeout_minutes", 0.1)
    world.set_signal(f"x = data.wide('mthret')\n    if len(x.T) < 200:\n        {ending}\n    return x")
    assert world.run() == EXIT_REFUSED
    assert only_report(world)["refusal"] == "not_stock_by_stock"
    assert (world.work() / "separation.log").read_text(encoding="ascii").startswith("half1: ChildFailed")


def test_a_file_that_cannot_be_split_is_an_input_problem(world):
    """Before: an honest paper was told "failed after paper code", and only after its code had run (red team, F1)."""
    raw = world.vault / "raw" / "crsp_monthly.csv"
    table = pd.read_csv(raw, dtype=str)
    first = table["MthCalDt"] == table["MthCalDt"].min()
    assert first.sum() > 1
    table[~first | (table["PERMNO"] == table.loc[first, "PERMNO"].iloc[0])].to_csv(raw, index=False)
    assert world.run() == EXIT_ERROR_REPORT
    error = only_report(world)["error"]
    assert (error["stage"], error["error_class"], error["child_exit"]) == ("load", "CannotBeHalved", "not_run")
    assert (error["file"], error["function"]) == ("pot/battery/separate.py", "check_can_be_halved")
    assert not (world.work() / "signal.log").exists()
    assert world.leaks() == []


@pytest.mark.parametrize("error", [ValueError, MemoryError, KeyError])
def test_trouble_while_drawing_the_halves_is_never_the_papers_fault(world, monkeypatch, error):
    def half_panels(*_):
        raise error("93436")
        yield

    monkeypatch.setattr(separate, "half_panels", half_panels)
    config = RunConfig(world.vault, world.source, "toy_momentum", "check", "r-20270203-001", "a" * 40, "b" * 64)
    assert run_vault(config) == EXIT_ERROR_REPORT
    report = from_bytes((world.work() / "staged" / "r-20270203-001.json").read_bytes())
    assert report["error"] == {"stage": "lookahead", "error_class": "CannotBeHalved"}


def test_an_error_before_the_signal_is_reported_without_its_message(world):
    raw = world.vault / "raw" / "crsp_monthly.csv"
    raw.write_text(raw.read_text(encoding="utf-8").replace("ShrOut", "Shares"), encoding="utf-8")
    assert world.run() == EXIT_ERROR_REPORT
    error = only_report(world)["error"]
    assert (error["stage"], error["error_class"], error["child_exit"]) == ("load", "ContractError", "not_run")
    assert (error["file"], error["function"]) == ("pot/vault/inputs.py", "load_crsp_monthly")


def test_an_endless_loop_is_stopped(world):
    world.set_signal("while True:\n        pass")
    world.set_rule("child_timeout_minutes", 0.05)
    assert world.run() == EXIT_ERROR_REPORT
    assert only_report(world)["error"] == {"stage": "signal", "error_class": "failed_after_paper_code"}
    assert "timeout" in (world.work() / "error.log").read_text(encoding="utf-8")  # the owner can still see why


def test_nothing_leaves_without_a_key(world):
    (world.vault / "gate" / "signing_key").unlink()
    assert world.run() == EXIT_NOTHING_LEFT
    assert not world.outbox.exists()


def test_strangers_in_the_outbox_go_back_into_the_vault(world):
    world.outbox.mkdir()
    (world.outbox / "rows.csv").write_text("x", encoding="utf-8")
    (world.outbox / "r-20270101-000.json").write_text("{}", encoding="utf-8")
    assert world.run() == EXIT_SCAN_FINDING
    assert sorted(path.name for path in world.outbox.iterdir()) == ["r-20270203-001.json", "r-20270203-001.json.sig"]
    assert (world.work() / "quarantine" / "rows.csv").exists()


def test_a_signed_report_must_have_its_own_name_and_a_clean_signature(checked):
    world = checked
    data = (world.outbox / "r-20270203-001.json").read_bytes()
    signature = (world.outbox / "r-20270203-001.json.sig").read_bytes()
    quarantine, signers = world.root / "quarantine", world.vault / "gate" / "release_signers"
    assert sweep_outbox(world.outbox, quarantine, signers) == 0
    (world.outbox / "93436.json").write_bytes(data)
    (world.outbox / "93436.json.sig").write_bytes(signature)
    assert sweep_outbox(world.outbox, quarantine, signers) == 2
    (world.outbox / "r-20270203-001.json.sig").write_bytes(signature + b"93436 0.0123\n")
    assert sweep_outbox(world.outbox, quarantine, signers) == 2
    assert list(world.outbox.iterdir()) == []


def test_a_leak_in_the_repository_raises_the_alarm(world):
    (world.repository / "notes.md").write_text(f"look at {world.marks.tag}", encoding="utf-8")
    assert world.run() == EXIT_SCAN_FINDING


PRINTED_SIZE = "[ {} rows x {} columns ]".format(3219187, 12)  # put together here, so that this file is not a finding


def test_a_finding_that_was_there_before_stops_the_session_before_a_run_is_spent(world):
    """Before: a harmless note in the repository was noticed only after the run, and held up every release (red team, F3)."""
    assert world.before(1) == EXIT_RELEASED
    assert not (world.work(1) / "before.txt").exists()
    for root in (world.repository, world.source):  # part of the commit, so its name is public
        (root / "docs").mkdir()
        (root / "docs" / "data-notes.md").write_text(f"It printed\n\n{PRINTED_SIZE}\n", encoding="utf-8")
    stranger = f"stock {world.marks.stock_prefix}017.txt"  # not part of it: its name could be a value
    (world.repository / stranger).write_text(PRINTED_SIZE, encoding="utf-8")
    assert world.before(2) == EXIT_NOT_CLEAN
    lines = (world.work(2) / "before.txt").read_text(encoding="ascii").splitlines()
    assert len(lines) == 3
    assert all(re.fullmatch(r"[12]: (canary|printed-table) \(1\) path [0-9a-f]{8}", line) for line in lines[:2])
    assert re.fullmatch(r"3: printed-table \(1\) path [0-9a-f]{8} docs/data-notes\.md", lines[2])
    assert not (world.vault / "gate" / "ledger").exists()
    assert not world.outbox.exists()
    (world.repository / stranger).unlink()


def test_a_file_that_appears_in_the_repository_during_a_run_raises_the_alarm(world):
    started = time.time()
    assert world.before() == EXIT_RELEASED
    assert world.stage() == EXIT_RELEASED
    (world.repository / "docs").mkdir()
    (world.repository / "docs" / "new.md").write_text(PRINTED_SIZE, encoding="utf-8")
    assert world.send([1], started) == EXIT_SCAN_FINDING


def test_a_module_that_would_shadow_a_library_stops_the_run(world):
    (world.source / "numpy.py").write_text("raise ValueError", encoding="utf-8")
    assert world.run() == EXIT_NOTHING_LEFT
    assert not world.outbox.exists()
