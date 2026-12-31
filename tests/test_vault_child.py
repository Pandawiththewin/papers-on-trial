import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pot.data.contract import ContractError
from pot.synth.canary import new_marks, write_canary_vault
from pot.synth.world import make_world
from pot.trial.runner import case_signal
from pot.vault.child import EXIT_BLOCKED, EXIT_ERROR
from pot.vault.inputs import load_crsp_monthly, load_panel, load_signal, save_panel, save_signal

REPO = Path(__file__).resolve().parents[1]
PANEL = make_world(seed=1, n_stocks=30, n_months=36)


def test_the_monthly_file_becomes_a_valid_panel(tmp_path):
    marks = new_marks()
    write_canary_vault(tmp_path, marks, n_stocks=30, n_months=36, premium_sd=0.0)
    panel = load_crsp_monthly(tmp_path)
    assert len(panel) == len(PANEL)
    assert list(panel["yyyymm"]) == list(PANEL["yyyymm"])
    assert np.allclose(panel["mthret"], PANEL["mthret"], atol=2e-4)  # four decimals, then the mark
    assert not any(marks.tag[:6] in str(value) for value in panel.iloc[0])


def test_there_must_be_exactly_one_monthly_file(tmp_path):
    with pytest.raises(ContractError, match="found 0"):
        load_crsp_monthly(tmp_path)
    path = write_canary_vault(tmp_path, new_marks(), n_stocks=3, n_months=24)
    shutil.copy(path, tmp_path / "raw" / "crsp_monthly.csv.gz")
    with pytest.raises(ContractError, match="found 2"):
        load_crsp_monthly(tmp_path)


def test_a_missing_column_is_named(tmp_path):
    path = write_canary_vault(tmp_path, new_marks(), n_stocks=3, n_months=24)
    pd.read_csv(path).drop(columns="ShrOut").to_csv(path, index=False)
    with pytest.raises(ContractError, match="shrout"):
        load_crsp_monthly(tmp_path)


def test_panels_and_signals_survive_the_trip(tmp_path):
    save_panel(tmp_path / "panel.npz", PANEL)
    panel = load_panel(tmp_path / "panel.npz")
    pd.testing.assert_frame_equal(panel, PANEL[panel.columns], check_dtype=False)
    signal = PANEL.pivot(index="yyyymm", columns="permno", values="mthret")
    save_signal(tmp_path / "signal.npz", signal)
    back = load_signal(tmp_path / "signal.npz", PANEL)
    assert np.array_equal(back.to_numpy(), signal.to_numpy(), equal_nan=True)
    assert list(back.columns) == list(signal.columns)


@pytest.mark.parametrize(
    "arrays",
    [
        {"months": np.array([196301]), "permnos": np.array([99999]), "values": np.zeros((1, 1))},
        {"months": np.array([180001]), "permnos": np.array([10001]), "values": np.zeros((1, 1))},
        {"months": np.array([196301, 196301]), "permnos": np.array([10001]), "values": np.zeros((2, 1))},
        {"months": np.array([196301]), "permnos": np.array([10001]), "values": np.zeros((2, 2))},
        {"months": np.array(["x"]), "permnos": np.array([10001]), "values": np.zeros((1, 1))},
    ],
)
def test_a_malformed_signal_is_refused(tmp_path, arrays):
    np.savez(tmp_path / "signal.npz", **arrays)
    with pytest.raises(ContractError):
        load_signal(tmp_path / "signal.npz", PANEL)


def test_a_pickled_signal_is_refused(tmp_path):
    np.savez(tmp_path / "signal.npz", months=np.array([{}], dtype=object), permnos=np.array([1]), values=np.zeros((1, 1)))
    with pytest.raises(ValueError):
        load_signal(tmp_path / "signal.npz", PANEL)


def run_child(tmp_path, body, imports=""):
    """Run a made-up case in the child process, against a copy of nothing but its own file."""
    case = tmp_path / "source" / "cases" / "demo"
    case.mkdir(parents=True)
    (case / "signal.py").write_text(f"{imports}\n\ndef compute_signal(data):\n    {body}\n", encoding="utf-8")
    shutil.copytree(REPO / "pot", tmp_path / "source" / "pot", ignore=shutil.ignore_patterns("__pycache__"))
    folder = tmp_path / "private"
    folder.mkdir()
    save_panel(tmp_path / "panel.npz", PANEL)
    command = [sys.executable, "-I", "-B", str(tmp_path / "source" / "pot" / "vault" / "child.py")]
    command += [str(tmp_path / "source"), "demo", str(tmp_path / "panel.npz"), str(folder)]
    done = subprocess.run(command, capture_output=True, timeout=120, stdin=subprocess.DEVNULL)
    return done.returncode, folder


def test_the_child_writes_the_signal(tmp_path):
    code, folder = run_child(tmp_path, "return data.wide('mthret')")
    assert code == 0
    assert load_signal(folder / "signal.npz", PANEL).shape == (36, 30)


def test_the_child_describes_an_error_without_its_message(tmp_path):
    code, folder = run_child(tmp_path, "raise KeyError('SECRETVALUE')")
    assert code == EXIT_ERROR
    note = (folder / "error.json").read_text(encoding="utf-8")
    assert json.loads(note)["classes"][0] == "builtins.KeyError"
    assert "SECRETVALUE" not in note


@pytest.mark.parametrize(
    "imports,body",
    [
        ("import socket", "socket.create_connection(('127.0.0.1', 9))"),
        ("import subprocess", "subprocess.run(['whoami'])"),
        ("import os", "os.system('whoami')"),
        ("", "open(r'{outside}', 'w')"),
        ("", "open(r'{panel}', 'rb')"),
        ("import os", "os.open(r'{outside}', os.O_CREAT | os.O_WRONLY)"),
        ("import os", "os.mkdir(r'{outside}')"),
        ("", "data.wide('mthret').to_csv(r'{outside}')"),
    ],
)
def test_reaching_outside_ends_the_child(tmp_path, imports, body):
    outside = tmp_path / "outside.txt"
    code, _ = run_child(tmp_path, body.format(outside=outside, panel=tmp_path / "panel.npz"), imports)
    assert code == EXIT_BLOCKED
    assert not outside.exists()


def test_the_child_gives_the_same_signal_as_the_engine(tmp_path):
    code, folder = run_child(
        tmp_path, "return cumulative_return(data, first_lag=11, last_lag=1)", "from pot.api import cumulative_return"
    )
    assert code == 0
    expected = case_signal("cases/toy_momentum", PANEL)
    assert np.array_equal(load_signal(folder / "signal.npz", PANEL).to_numpy(), expected.to_numpy(), equal_nan=True)
