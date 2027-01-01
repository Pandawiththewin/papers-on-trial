import re
from functools import partial

import pytest

from pot import cli
from pot.battery import run as battery
from pot.battery.null_world import check_null_world
from pot.battery.planted import PLANTED, PLANTED_ANNUAL, write_case
from pot.cli import main
from pot.synth.world import make_world


def test_run_synth_prints_a_summary(capsys):
    code = main(["run-synth", "cases/toy_momentum", "--seed", "1"])
    out = capsys.readouterr().out
    assert code == 0
    assert out.startswith("months=")
    assert "mean_monthly=" in out and " t=" in out


@pytest.mark.parametrize(
    "world,expected",
    [("lasting", "verdict: Still works"), ("fading", "verdict: Faded (before costs)"), ("none", "verdict: Never worked (before costs)")],
)
def test_judge_synth_prints_the_verdict(capsys, world, expected):
    code = main(["judge-synth", "cases/toy_momentum", "--world", world])
    lines = capsys.readouterr().out.splitlines()
    assert code == 0
    assert lines[0].startswith(expected)
    assert lines[1].startswith("own years 1965-1975: months=132")
    assert lines[2].startswith("after publication, from 1977: months=432")


def test_judge_synth_with_costs(capsys, monkeypatch):
    monkeypatch.setattr(cli, "make_world", partial(make_world, n_stocks=80))
    assert main(["judge-synth", "cases/toy_momentum"]) == 0
    before = capsys.readouterr().out.splitlines()
    assert main(["judge-synth", "cases/toy_momentum", "--costs"]) == 0
    after = capsys.readouterr().out.splitlines()

    def mean(line):
        return float(re.search(r"mean_monthly=(\S+)", line)[1])

    assert len(before) == 3 and len(after) == 8
    assert before[0] == "verdict: Still works (before costs)"
    assert after[0].startswith("verdict: ") and "(before costs)" not in after[0]
    for gross, net in zip(before[1:], after[1:3]):
        assert gross.split(" mean")[0] == net.split(" mean")[0]  # the same months
        assert mean(net) < mean(gross)
    number = r"(\d+\.\d+)%"
    long, short = re.fullmatch(f"turnover a month, one way: long {number}, short {number}", after[3]).groups()
    cost = re.fullmatch(f"cost a month: {number}", after[4])[1]
    spread = re.fullmatch(f"average spread paid: {number}", after[5])[1]
    # The cost is the one-way turnover of both sides times the full spread.
    assert float(cost) == pytest.approx((float(long) + float(short)) * float(spread) / 100, abs=0.01)
    phrases = "from closing quotes, estimated from prices and volume, borrowed from a similar stock, rule of thumb"
    shares = re.fullmatch("spreads: " + ", ".join(rf"{name} (\d+)%" for name in phrases.split(", ")), after[6]).groups()
    assert abs(sum(map(int, shares)) - 100) <= 2
    half, double, changes = re.fullmatch(r"at half cost: (.+); at double cost: (.+); changes: (yes|no)", after[7]).groups()
    assert changes == ("no" if {half, double} == {after[0].removeprefix("verdict: ")} else "yes")


@pytest.fixture
def small_world(monkeypatch):
    monkeypatch.setattr(cli, "make_world", partial(make_world, n_stocks=60, n_months=72))


def test_battery_passes_the_toy_case(capsys, small_world):
    code = main(["battery", "cases/toy_momentum", "--skip-null-world"])
    lines = capsys.readouterr().out.splitlines()
    assert code == 0
    assert [line.split(":")[0] for line in lines] == ["lint", "truncation", "poison", "each stock on its own", "null world", "battery"]
    assert lines[-1] == "battery: pass"


def test_battery_exits_non_zero_on_failure(capsys, tmp_path, small_world):
    code = main(["battery", str(write_case(PLANTED["next_month_return"], "cases/toy_momentum", tmp_path)), "--skip-null-world"])
    assert code == 1
    assert capsys.readouterr().out.splitlines()[-1] == "battery: FAIL"


# Cases that declare accounts

GROWTH, YIELD = "cases/toy_asset_growth", "cases/toy_earnings_yield"
EFFECT = "planted effect: low asset growth and a high earnings yield"


def printed(capsys, *args):
    code = main([str(arg) for arg in args])
    return code, capsys.readouterr().out.splitlines()


@pytest.mark.parametrize("case", [GROWTH, YIELD])
def test_run_synth_on_a_case_with_accounts(capsys, case):
    code, lines = printed(capsys, "run-synth", case)
    assert code == 0
    assert float(lines[0].split(" t=")[1]) > 3
    assert lines[1:] == [EFFECT]
    _, flat = printed(capsys, "run-synth", case, "--premium-sd", 0)
    assert abs(float(flat[0].split(" t=")[1])) < 3
    assert flat[1:] == ["planted effect: none"]


@pytest.mark.parametrize("case", [GROWTH, YIELD])
@pytest.mark.parametrize("world,expected", [("lasting", "Still works"), ("fading", "Faded"), ("none", "Never worked")])
def test_judge_synth_on_a_case_with_accounts(capsys, case, world, expected):
    code, lines = printed(capsys, "judge-synth", case, "--world", world)
    assert code == 0
    assert lines[0] == f"verdict: {expected} (before costs)"
    assert lines[1].startswith("own years 1965-1975: months=")
    assert lines[2].startswith("after publication, from 1977: months=432")
    assert lines[3:] == [EFFECT if world != "none" else "planted effect: none"]


@pytest.mark.parametrize("case", [GROWTH, YIELD])
def test_judge_synth_with_costs_on_a_case_with_accounts(capsys, monkeypatch, case):
    monkeypatch.setattr(cli, "make_world", partial(make_world, n_stocks=80))
    for world, expected in (("lasting", "Still works"), ("fading", "Faded")):
        _, before = printed(capsys, "judge-synth", case, "--world", world)
        code, after = printed(capsys, "judge-synth", case, "--world", world, "--costs")
        assert code == 0
        assert after[0].startswith(f"verdict: {expected}") and "before costs" not in after[0]
        assert [line.split(" mean")[0] for line in after[1:3]] == [line.split(" mean")[0] for line in before[1:3]]
        means = [[float(re.search(r"mean_monthly=(\S+)", line)[1]) for line in lines[1:3]] for lines in (before, after)]
        cost = float(re.fullmatch(r"cost a month: (\d+\.\d+)%", after[4])[1]) / 100
        assert all(0.5 * cost < gross - net < 2 * cost for gross, net in zip(*means))
        assert after[3].startswith("turnover a month, one way: long ") and after[7].startswith("at half cost: ")
        assert after[8:] == [EFFECT]


@pytest.mark.parametrize("case", [GROWTH, YIELD])
def test_battery_on_a_case_with_accounts(capsys, small_world, monkeypatch, case):
    monkeypatch.setattr(battery, "check_null_world", partial(check_null_world, n_stocks=60, n_months=120))
    code, lines = printed(capsys, "battery", case)
    assert code == 0
    assert [line.split(" (")[0] for line in lines] == [
        "lint: pass", "truncation: pass", "poison: pass", "each stock on its own: pass", "null world: pass", "battery: pass",
    ]  # fmt: skip


def test_battery_catches_a_mistake_with_accounts(capsys, small_world, tmp_path):
    case = write_case(PLANTED_ANNUAL["one_month_early_and_filled"], GROWTH, tmp_path)
    code, lines = printed(capsys, "battery", case, "--skip-null-world")
    assert code == 1
    assert [line.split(" (")[0] for line in lines[:3]] == ["lint: FAIL", "truncation: FAIL", "poison: FAIL"]


def test_the_help_says_what_is_planted_for_a_case_with_accounts(capsys):
    with pytest.raises(SystemExit):
        main(["judge-synth", "--help"])
    assert "asset growth and a high earnings yield" in " ".join(capsys.readouterr().out.split())
