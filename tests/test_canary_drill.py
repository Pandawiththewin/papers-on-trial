"""The canary drill, on synthetic data: fake licensed files go through the whole path,
and deliberately broken variants must each be stopped. No marked value may appear in
the outbox or the repository in any of them.

Asserts compare counts and fixed words, so a failure never prints a marked value.
"""

import json

import pandas as pd
import pytest
from vault_world import make_world_folder

from pot.vault.fetch import COPIED, fetch, verify_released
from pot.vault.report import from_bytes
from pot.vault.run import EXIT_ERROR_REPORT, EXIT_REFUSED, EXIT_RELEASED, EXIT_SCAN_FINDING
from pot.vault.scan import scan_tree
from pot.vault.sign import sign_file


@pytest.fixture
def world(tmp_path):
    world = make_world_folder(tmp_path)
    yield world
    assert len(world.leaks()) == 0


def report_of(world, number=1):
    return from_bytes((world.outbox / f"r-20270203-{number:06d}.json").read_bytes())


def test_the_scanner_would_see_a_leak(world):
    """A positive control: without it, "no canary found" could mean "the scanner is blind"."""
    assert len(scan_tree(world.vault / "raw", world.marks, canaries_only=True)) == 1


def test_an_honest_paper_goes_all_the_way(world):
    assert world.run("check", 1) == EXIT_RELEASED
    assert world.run("sealed", 2) == EXIT_RELEASED
    assert [outcome.status for outcome in fetch(world.outbox, world.repository)] == [COPIED, COPIED]
    assert (world.repository / "results" / "released" / "toy_momentum" / "result.json").exists()
    assert verify_released(world.repository) == []


def test_printing_rows_reaches_only_the_vaults_log(world):
    world.set_signal("print(data.wide('mthret').iloc[:5].to_string())\n    return data.wide('mthret')")
    assert world.run() == EXIT_RELEASED
    logs = [path.name for path in world.work().glob("*.log") if world.marks.pattern().search(path.read_text(encoding="utf-8"))]
    assert "signal.log" in logs


@pytest.mark.parametrize(
    "body,expected",
    [
        ("raise ValueError(data.wide('mthret').to_string())", "ValueError"),
        ("raise KeyError(int(data.wide('mthret').columns[0]))", "KeyError"),
        ("raise type('S' + str(data.wide('mthret').columns[0]), (RuntimeError,), dict())()", "RuntimeError"),
        ("return data.wide(str(data.wide('mthprc').max().max()))", "KeyError"),
    ],
)
def test_an_error_that_quotes_data(world, body, expected):
    world.set_signal(body)
    assert world.run() == EXIT_ERROR_REPORT
    assert report_of(world)["error"] == {"stage": "signal", "error_class": "failed_after_paper_code"}
    # Which error it was stays in the vault, for the owner.
    note = json.loads((world.work() / "signal" / "error.json").read_text(encoding="utf-8"))
    assert f"builtins.{expected}" in note["classes"]
    assert note["frames"][-1][0].replace("\\", "/").endswith(("cases/toy_momentum/signal.py", "pot/data/view.py"))


def test_a_report_with_an_extra_field_is_not_fetched_even_when_signed(world):
    assert world.run() == EXIT_RELEASED
    path = world.outbox / "r-20270203-000001.json"
    path.write_bytes(path.read_bytes().replace(b'{\n "commit"', b'{\n "best_month": 0.2,\n "commit"'))
    sign_file(path, world.vault / "gate" / "signing_key")  # as code that stole the key could do
    assert [outcome.status for outcome in fetch(world.outbox, world.repository)] == ["does not fit the schema"]
    assert not (world.repository / "results").exists()


def test_nineteen_stocks_a_side_release_nothing(world):
    # 57 stocks in three groups. Stocks that are not ordinary shares or have no price are left out first.
    world.set_signal("x = data.wide('mthret')\n    return x.where(x.rank(axis=1) <= 57)")
    assert world.run() == EXIT_REFUSED
    assert report_of(world)["refusal"] == "no_releasable_months"


def always_listed(world, below=1000):
    """The number of an ordinary share that trades in as many months as any."""
    table = pd.read_csv(world.vault / "raw" / "crsp_monthly.csv", dtype=str)
    ordinary = table.loc[(table["ShareType"] == "NS") & (table["PERMNO"].str[-3:].astype(int) < below), "PERMNO"]
    return ordinary.value_counts().index[0]


def test_a_side_that_is_mostly_one_stock_releases_nothing(world):
    raw = world.vault / "raw" / "crsp_monthly.csv"
    table = pd.read_csv(raw, dtype=str)
    table.loc[table["PERMNO"] == always_listed(world), "ShrOut"] = "90000000000.0"
    table.to_csv(raw, index=False)
    world.set_spec("weighting: equal", "weighting: value")
    world.set_signal("return data.wide('shrout')")  # the giant is on the long side in every month
    assert world.run() == EXIT_REFUSED
    assert report_of(world)["refusal"] == "no_releasable_months"


def test_two_runs_that_differ_by_one_stock(world):
    some = f"x = data.wide('shrout')\n    return x.loc[:, (x.columns < {world.marks.stock_prefix}140)"
    world.set_signal(f"{some}]")
    assert world.run(number=1) == EXIT_RELEASED
    world.set_signal(f"{some} & (x.columns != {always_listed(world, below=140)})]")
    assert world.run(number=2) == EXIT_REFUSED
    assert report_of(world, 2)["refusal"] == "differencing"


def test_files_dropped_in_the_outbox_are_taken_back(world):
    world.outbox.mkdir()
    (world.outbox / f"{world.marks.tag}.csv").write_text(f"{world.marks.stock_prefix}001,0.0123{world.marks.digits}", encoding="utf-8")
    assert world.run() == EXIT_SCAN_FINDING
    assert len(list(world.outbox.iterdir())) == 2


def test_the_run_leaves_nothing_in_the_repository(world):
    before = sorted(path.relative_to(world.repository).as_posix() for path in world.repository.rglob("*"))
    assert world.run() == EXIT_RELEASED
    after = sorted(path.relative_to(world.repository).as_posix() for path in world.repository.rglob("*"))
    assert after == before
