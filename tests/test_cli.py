import pytest

from pot.cli import main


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
