import pytest
from vault_world import make_world_folder

from pot.synth.world import make_world
from pot.trial.runner import run_case
from pot.vault.report import from_bytes
from pot.vault.run import EXIT_ERROR_REPORT, EXIT_NOTHING_LEFT, EXIT_REFUSED, EXIT_RELEASED, EXIT_SCAN_FINDING


@pytest.fixture
def world(tmp_path):
    return make_world_folder(tmp_path)


def only_report(world):
    (path,) = world.outbox.glob("*.json")
    return from_bytes(path.read_bytes())


def report_of(world, number):
    return from_bytes((world.outbox / f"r-20270203-{number:06d}.json").read_bytes())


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


def test_a_check_run_never_sees_data_after_the_sample(world):
    world.set_signal("return data.wide('mthret') * (1.0 if len(data.months) == 156 else None)")
    # 196301 to 197512 is 156 months; the file goes on to 197604. Any other length would be an error.
    world.set_rule("lookahead_cuts", 0)
    assert world.run("check") == EXIT_RELEASED


def test_a_sealed_run_releases_the_series_once(world):
    assert world.run("check", 1) == EXIT_RELEASED
    assert world.run("sealed", 2) == EXIT_RELEASED
    sealed = report_of(world, 2)
    assert sealed["series"][0]["month"] == 196501
    assert sealed["windows"]["own"]["mean"] == report_of(world, 1)["windows"]["own"]["mean"]
    first = (world.outbox / "r-20270203-000002.json").read_bytes()
    # Asking again gives the same file, even if the code has changed since. A check is refused.
    for name in ("r-20270203-000002.json", "r-20270203-000002.json.sig"):
        (world.outbox / name).unlink()
    world.set_signal("return data.wide('mthret')")
    assert world.run("sealed", 3) == EXIT_RELEASED
    assert (world.outbox / "r-20270203-000002.json").read_bytes() == first
    assert not (world.outbox / "r-20270203-000003.json").exists()
    assert world.run("check", 4) == EXIT_REFUSED
    assert report_of(world, 4)["refusal"] == "already_sealed"


def test_too_many_checks_are_refused(world):
    world.set_rule("max_check_releases", 1)
    assert world.run("check", 1) == EXIT_RELEASED
    assert world.run("check", 2) == EXIT_REFUSED
    assert report_of(world, 2)["refusal"] == "too_many_checks"


def test_code_the_lint_refuses_never_runs(world):
    world.set_signal("raise ValueError", "import os")
    assert world.run() == EXIT_REFUSED
    assert only_report(world)["refusal"] == "case_code_rejected"


def test_a_signal_that_uses_the_whole_sample_is_refused(world):
    world.set_signal("x = data.wide('mthret')\n    return x - x.mean()")
    assert world.run() == EXIT_REFUSED
    assert only_report(world)["refusal"] == "lookahead_failed"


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
    assert only_report(world)["error"]["child_exit"] == "timeout"


def test_nothing_leaves_without_a_key(world):
    (world.vault / "gate" / "signing_key").unlink()
    assert world.run() == EXIT_NOTHING_LEFT
    assert not world.outbox.exists()


def test_strangers_in_the_outbox_go_back_into_the_vault(world):
    world.outbox.mkdir()
    (world.outbox / "rows.csv").write_text("x", encoding="utf-8")
    (world.outbox / "r-20270101-000000.json").write_text("{}", encoding="utf-8")
    assert world.run() == EXIT_SCAN_FINDING
    assert sorted(path.name for path in world.outbox.iterdir()) == ["r-20270203-000001.json", "r-20270203-000001.json.sig"]
    assert (world.work() / "quarantine" / "rows.csv").exists()


def test_a_leak_in_the_repository_raises_the_alarm(world):
    (world.repository / "notes.md").write_text(f"look at {world.marks.tag}", encoding="utf-8")
    assert world.run() == EXIT_SCAN_FINDING


def test_a_module_that_would_shadow_a_library_stops_the_run(world):
    (world.source / "numpy.py").write_text("raise ValueError", encoding="utf-8")
    assert world.run() == EXIT_NOTHING_LEFT
    assert not world.outbox.exists()
