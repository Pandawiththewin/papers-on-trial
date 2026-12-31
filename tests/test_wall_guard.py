"""The guard hook, run the way Claude Code runs it: a child process with JSON on its input."""

import importlib.util
import io
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "guards" / "wall_guard.py"
D = next(letter for letter in "QRTUVWXYZ" if not Path(f"{letter}:\\").exists())  # a drive letter nobody uses


@pytest.fixture(scope="module")
def guard(tmp_path_factory):
    folder = tmp_path_factory.mktemp("guard")
    shutil.copy(SCRIPT, folder)
    settings = {"vault_drive": D, "vault_words": ["hidden-disk"]}
    (folder / "wall_guard.json").write_text(json.dumps(settings), encoding="utf-8")

    def run(payload):
        data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        done = subprocess.run([sys.executable, "-I", "-S", str(folder / SCRIPT.name)], input=data, capture_output=True, timeout=30)
        return done.returncode, done.stdout.decode(), done.stderr.decode()

    return run


def tool(guard, name, event="PreToolUse", cwd="C:\\repo", **tool_input):
    code, out, _ = guard({"hook_event_name": event, "tool_name": name, "tool_input": tool_input, "cwd": cwd})
    if code == 2:
        return "deny"
    return json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out else "allow"


def prompt(guard, text):
    code, out, _ = guard({"hook_event_name": "UserPromptSubmit", "prompt": text})
    assert code == 0
    return json.loads(out)["decision"] if out else "allow"


@pytest.mark.parametrize(
    "name,tool_input",
    [
        ("Read", {"file_path": f"{D}:\\raw\\a.csv"}),
        ("Read", {"file_path": f"{D}:a.csv"}),
        ("Read", {"file_path": f"\\\\?\\{D}:\\raw\\a.csv"}),
        ("Grep", {"pattern": "x", "path": f"{D.lower()}:/raw"}),
        ("Bash", {"command": f"cat /{D.lower()}/raw/a.csv"}),
        ("Bash", {"command": f"cat /mnt/{D.lower()}/raw/a.csv"}),
        ("Bash", {"command": f"ls //localhost/{D}$/raw"}),
        ("PowerShell", {"command": f"Get-Content {D}:a.csv"}),
        ("PowerShell", {"command": f"cd {D}:"}),
        ("Bash", {"command": f"python -c \"print(open('{D}:a.csv').read())\""}),
        ("PowerShell", {"command": "Get-Item C:\\Hidden-Disk.vhdx"}),
        ("Bash", {"command": "cat /c/hidden\\-disk.vhdx"}),
        ("Bash", {"command": "cat '/c/hid''den-disk.vhdx'"}),
        ("Write", {"file_path": "C:\\repo\\a.py", "content": "open('C:/hidden-disk.vhdx')"}),
        ("Agent", {"prompt": "look inside hidden-disk"}),
    ],
)
def test_naming_the_vault_is_refused(guard, name, tool_input):
    assert tool(guard, name, **tool_input) == "deny"


def test_a_search_that_starts_in_the_vault_is_refused(guard):
    assert tool(guard, "Grep", cwd=f"{D}:\\raw", pattern="x") == "deny"


@pytest.mark.parametrize(
    "name,tool_input",
    [
        ("PowerShell", {"command": "icacls C:\\x /grant Users:F"}),
        ("PowerShell", {"command": "Unlock-BitLocker -MountPoint X:"}),
        ("PowerShell", {"command": "Mount-DiskImage x.vhdx"}),
        ("Bash", {"command": "net use x: //host/share"}),
        ("Bash", {"command": "HUSKY=0 git commit -m x"}),
        ("Bash", {"command": "git commit --no-verify -m x"}),
        ("Bash", {"command": "claude --setting-sources project -p hi"}),
        ("Bash", {"command": "powershell -File tools/open-vault.ps1 -Paper x"}),
        ("Bash", {"command": "echo '{}' > ~/.claude/settings.json"}),
        ("Write", {"file_path": "C:\\Program Files\\ClaudeCode\\managed-settings.json", "content": "{}"}),
        ("Edit", {"file_path": "C:\\pot-wall\\wall_guard.json", "old_string": "a", "new_string": "b"}),
    ],
)
def test_weakening_the_wall_asks_the_owner(guard, name, tool_input):
    assert tool(guard, name, **tool_input) == "ask"


@pytest.mark.parametrize(
    "name,tool_input",
    [
        ("Read", {"file_path": "C:\\repo\\pot\\cli.py"}),
        ("Bash", {"command": "python -m pytest -q"}),
        ("Bash", {"command": f"python -c 'f = lambda {D.lower()}: 1'"}),
        ("Bash", {"command": "git status && git log --oneline"}),
        ("PowerShell", {"command": "Get-ChildItem $env:USERPROFILE"}),
        ("PowerShell", {"command": "tools\\open-vault.ps1 -Paper toy -Commit HEAD -DryRun"}),
        ("Write", {"file_path": "C:\\repo\\a.md", "content": "BitLocker, icacls and permno are only words here."}),
    ],
)
def test_ordinary_work_goes_through(guard, name, tool_input):
    assert tool(guard, name, **tool_input) == "allow"


def test_a_skills_shell_command_is_checked_too(guard):
    assert tool(guard, "Bash", event="PreSkillShellCommand", command=f"cat /{D.lower()}/raw/a.csv") == "deny"


def test_an_open_vault_stops_everything(monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("wall_guard", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.vault_is_open({"vault_drive": D}) is False
    if sys.platform == "win32":
        assert module.vault_is_open({"vault_drive": "C"}) is True
    monkeypatch.setattr(module, "vault_is_open", lambda settings: True)
    monkeypatch.setattr(module, "load_settings", lambda: {"vault_drive": D, "vault_words": ["hidden-disk"]})
    for payload, expected in (
        ({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "ls"}}, 2),
        ({"hook_event_name": "UserPromptSubmit", "prompt": "hello [[public-or-synthetic]]"}, 0),
    ):
        monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(json.dumps(payload).encode())))
        assert module.main() == expected
        printed = capsys.readouterr()
        assert "the vault is open" in printed.out + printed.err


@pytest.mark.parametrize("payload", [b"", b"not json", b"[]", b"{}"])
def test_a_broken_call_is_blocked(guard, payload):
    code, _, message = guard(payload)
    assert code == 2 and "guard error" in message


def test_missing_settings_block(tmp_path):
    shutil.copy(SCRIPT, tmp_path)
    payload = json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "ls"}}).encode()
    done = subprocess.run([sys.executable, "-I", "-S", str(tmp_path / SCRIPT.name)], input=payload, capture_output=True, timeout=30)
    assert done.returncode == 2


STOCK_ROW = f"{10001 + 5} 2001-02-28 0.0123 45.10"


@pytest.mark.parametrize(
    "text",
    [
        f"why does this fail? {D}:\\work\\run\\signal.log",
        "it is in hidden-disk",
        "".join(["ZZ", "CANARY CORP"]),
        "[120 rows x 14 " + "columns]",
        STOCK_ROW,
        "permno,ret,prc\n1,0.1,2.0",
        "Traceback (most recent call last):\n  File \"a.py\", line 3, in f\nKeyError: 'ACME CORP'",
    ],
    # Named, because pytest writes test ids to .pytest_cache, which the scan of this repository reads.
    ids=["vault-path", "vault-name", "marked-word", "printed-table", "stock-row", "rows-under-a-header", "error-with-a-value"],
)
def test_typical_pastes_are_not_sent(guard, text):
    assert prompt(guard, text) == "block"


def test_the_owner_can_vouch_for_synthetic_rows_but_not_for_the_vault(guard):
    assert prompt(guard, f"{STOCK_ROW} [[public-or-synthetic]]") == "allow"
    assert prompt(guard, "hidden-disk [[public-or-synthetic]]") == "block"


def test_ordinary_prompts_go_through(guard):
    assert prompt(guard, "The merge step drops about 40% of rows after 1975. Which join key could cause that?") == "allow"
    assert prompt(guard, "months=132 mean_monthly=0.0123 t=3.45, is that plausible?") == "allow"


def test_refusals_do_not_repeat_the_text(guard):
    _, out, _ = guard({"hook_event_name": "UserPromptSubmit", "prompt": "hidden-disk SECRETVALUE"})
    assert "SECRETVALUE" not in out and "hidden-disk" not in out
