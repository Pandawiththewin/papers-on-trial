from pot.cli import main


def test_run_synth_prints_a_summary(capsys):
    code = main(["run-synth", "cases/toy_momentum", "--seed", "1"])
    out = capsys.readouterr().out
    assert code == 0
    assert out.startswith("months=")
    assert "mean_monthly=" in out and " t=" in out
