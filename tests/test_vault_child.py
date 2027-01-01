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


def test_an_empty_industry_code_means_unknown_and_a_broken_one_is_refused(tmp_path):
    """The real file leaves the code empty for some rows. That must not stop the load, and it is not a financial firm."""
    path = write_canary_vault(tmp_path, new_marks(), n_stocks=3, n_months=24)
    table = pd.read_csv(path)
    table["SICCD"] = table["SICCD"].astype("float64")
    table.loc[[0, 5], "SICCD"] = np.nan
    table.to_csv(path, index=False)
    panel = load_crsp_monthly(tmp_path)
    assert panel["siccd"].dtype == "int64" and list(panel["siccd"].iloc[[0, 5]]) == [0, 0]
    assert (panel["siccd"].drop(index=[0, 5]) == table["SICCD"].drop(index=[0, 5]).astype("int64")).all()
    table.loc[1, "SICCD"] = 6021.5
    table.to_csv(path, index=False)
    with pytest.raises(ContractError, match="siccd is not a whole number in 1 rows"):
        load_crsp_monthly(tmp_path)


def test_a_price_with_a_minus_sign_is_read_as_the_price(tmp_path):
    """Older files mark a price taken from quotes with a minus sign. Paper code must never see the mark as a price."""
    path = write_canary_vault(tmp_path, new_marks(), n_stocks=3, n_months=24)
    table = pd.read_csv(path)
    before = load_crsp_monthly(tmp_path)
    table.loc[[2, 7], "MthPrc"] = -table.loc[[2, 7], "MthPrc"]
    table.to_csv(path, index=False)
    after = load_crsp_monthly(tmp_path)
    assert (after["mthprc"] >= 0).all() and np.allclose(after["mthprc"], before["mthprc"])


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


@pytest.mark.parametrize(
    "imports,body",
    [
        ("import sqlite3", "sqlite3.connect(r'{outside}')"),
        ("import mmap", "mmap.mmap(-1, 16)"),
        ("import ctypes, sys", "ctypes.CDLL('kernel32' if sys.platform == 'win32' else None)"),
        ("import ssl", "ssl.create_default_context()"),  # OpenSSL writes a key log without telling Python
        ("import os", "os.rename(r'{panel}', r'{outside}')"),
        ("import os", "os.remove(r'{panel}')"),
        ("import os", "os.utime(r'{panel}', (0, 0))"),
        ("import os", "os.link(r'{panel}', r'{outside}')"),
        ("import shutil", "shutil.copyfile(__file__, r'{outside}')"),
        ("import urllib.request", "urllib.request.urlopen('http://127.0.0.1:9')"),
        ("import ftplib", "ftplib.FTP('127.0.0.1', timeout=1)"),
        ("import smtplib", "smtplib.SMTP('127.0.0.1', 9, timeout=1)"),
    ],
)
def test_each_way_out_ends_the_child(tmp_path, imports, body):
    outside, panel = tmp_path / "outside.txt", tmp_path / "panel.npz"
    code, _ = run_child(tmp_path, body.format(outside=outside, panel=panel), imports)
    assert code == EXIT_BLOCKED
    assert not outside.exists() and panel.stat().st_mtime > 0


@pytest.mark.parametrize(
    "event,arguments",
    [
        # Announced and not done, because doing it would touch this PC if the hook had a hole.
        ("winreg.SetValue", ""),
        ("webbrowser.open", "'about:blank'"),
        ("os.startfile", "'x', 'open'"),
        ("os.exec", "'x', [], None"),
        ("os.spawn", "0, 'x', [], None"),
        ("os.kill", "0, 0"),
        ("os.add_dll_directory", "'x'"),
        ("os.chown", "r'{outside}', 0, 0, -1"),
        ("_winapi.CreateFile", "r'{outside}', 0, 0, 0, 0"),
        ("_posixsubprocess.fork_exec", "[], [], None"),
        ("_wmi.exec_query", "'x'"),
        ("msvcrt.open_osfhandle", "0, 0"),
        ("sqlite3.load_extension", "None, 'x'"),
        ("imaplib.open", "None, 'x', 1"),
        ("pty.spawn", "['x']"),
        ("syslog.syslog", "0, 'x'"),
        ("sys.remote_exec", "0, 'x'"),
        ("cpython.PyInterpreterState_New", ""),  # a new interpreter would have no hook
        ("import", "'x', r'{outside}.pyd', None, None, None"),  # native code from outside Python's folders
        ("import", "'_tkinter', None, [], [], []"),  # Tcl opens files without telling Python
        ("import", "'_overlapped', None, [], [], []"),
    ],
)
def test_each_announced_way_out_ends_the_child(tmp_path, event, arguments):
    call = f"sys.audit('{event}', {arguments})".format(outside=tmp_path / "outside")
    assert run_child(tmp_path, call, "import sys")[0] == EXIT_BLOCKED


def test_replacing_the_exit_function_does_not_switch_the_hook_off(tmp_path):
    outside = tmp_path / "outside.txt"
    code, _ = run_child(tmp_path, f"os._exit = lambda code: None\n    open(r'{outside}', 'w').write('x')", "import os")
    assert code == EXIT_BLOCKED
    assert not outside.exists()


def test_native_code_in_the_childs_own_folder_is_not_loaded(tmp_path):
    call = f"sys.audit('import', 'x', r'{tmp_path / 'private' / 'x.pyd'}', None, None, None)"
    assert run_child(tmp_path, call, "import sys")[0] == EXIT_BLOCKED


def test_honest_numpy_and_pandas_work_is_not_disturbed(tmp_path):
    lines = [
        "x = data.wide('mthret')",
        "y = np.log1p(x).rolling(6, min_periods=3).std() + x.ewm(span=3).mean() + x.expanding().corr(x.mean(axis=1))",
        "long = x.stack().rename('r').reset_index()",
        "long['group'] = long.groupby('yyyymm')['r'].transform(lambda r: pd.qcut(r, 3, labels=False, duplicates='drop'))",
        "long['when'] = pd.to_datetime(long['yyyymm'].astype(str), format='%Y%m').dt.strftime('%Y-%m').str.upper()",
        "long = long.merge(long.groupby('when', as_index=False)['r'].median(), on='when', suffixes=('', '_mid')).sort_values('r')",
        "np.linalg.lstsq(np.vander(np.arange(9.0), 3), np.random.default_rng(1).normal(size=9), rcond=None)",
        "wide = long.pivot_table(index='yyyymm', columns='permno', values='r_mid', aggfunc='first')",
        "str(x.describe())",
        "return y.rank(axis=1, pct=True).add(wide, fill_value=0.0)",
    ]
    code, folder = run_child(tmp_path, "\n    ".join(lines), "import numpy as np\nimport pandas as pd")
    assert code == 0
    assert load_signal(folder / "signal.npz", PANEL).notna().to_numpy().any()


def test_the_child_gives_the_same_signal_as_the_engine(tmp_path):
    code, folder = run_child(
        tmp_path, "return cumulative_return(data, first_lag=11, last_lag=1)", "from pot.api import cumulative_return"
    )
    assert code == 0
    expected = case_signal("cases/toy_momentum", PANEL)
    assert np.array_equal(load_signal(folder / "signal.npz", PANEL).to_numpy(), expected.to_numpy(), equal_nan=True)
