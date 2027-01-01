"""The launcher in dry-run mode: an ordinary folder stands in for the vault. Windows only."""

import json
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest
from vault_keys import protect_copied_key
from vault_world import PAPER, World

from pot.vault.report import from_bytes

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="the launcher is a Windows script")
REPO = Path(__file__).resolve().parents[1]
TEXT = {".py", ".yaml", ".ps1", ".md", ""}


class Setup:
    """The fake world of vault_world.py, with its repository turned into a real git repository."""

    def __init__(self, world):
        self.world = world
        self.repository, self.vault, self.outbox = world.repository, world.vault, world.outbox
        self.flag = world.root / "claude-is-running"
        self.config = world.root / "wall.json"
        # Installed outside the repository, as the owner does it.
        self.launcher = world.root / "open-vault.ps1"

    def build(self):
        shutil.copytree(REPO / "pot", self.repository / "pot", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(self.world.source / "protocol" / "release_rules.yaml", self.repository / "protocol")
        (self.repository / "tools").mkdir()
        shutil.copy(REPO / "tools" / "open-vault.ps1", self.repository / "tools")
        (self.repository / ".gitattributes").write_text("* text=auto eol=lf\n", encoding="utf-8")
        for path in self.repository.rglob("*"):
            if path.is_file() and path.suffix in TEXT:
                path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n"))
        shutil.rmtree(self.world.source)  # the launcher must export its own copy
        self.write_settings()
        shutil.copy(self.repository / "tools" / "open-vault.ps1", self.launcher)
        self.git("init", "-q")
        self.commit()

    def write_settings(self):
        settings = {
            "vault_folder": str(self.vault),
            "python": sys.executable,
            "repository": str(self.repository),
            "outbox": str(self.outbox),
            "claude_flag": str(self.flag),
            "run_whole_minutes": 1,
            "seconds_per_minute": 1,
        }
        self.config.write_text(json.dumps(settings), encoding="utf-8")

    def change_settings(self, **changes):
        """None takes a setting out."""
        settings = {**json.loads(self.config.read_text(encoding="utf-8")), **changes}
        kept = {name: value for name, value in settings.items() if value is not None}
        self.config.write_text(json.dumps(kept), encoding="utf-8")

    def git(self, *arguments):
        identity = ["-c", "user.name=test", "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false"]
        done = subprocess.run(["git", *identity, *arguments], cwd=self.repository, capture_output=True, text=True, check=True)
        return done.stdout.strip()

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "test")

    def start(self, *arguments, commit="HEAD"):
        """Always a dry run. No test may start the launcher without -DryRun."""
        command = ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(self.launcher)]
        command += ["-Config", str(self.config), "-Commit", commit, *arguments, "-DryRun"]
        done = subprocess.run(command, capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)
        assert not (self.vault / "OPEN").exists(), "the vault was left open"
        assert self.world.marks.pattern().search(done.stdout + done.stderr) is None, "a marked value was printed"
        return done.returncode, done.stdout

    def approve(self):
        assert self.start("-Approve")[0] == 0

    def paper(self, mode="check"):
        return self.start("-Paper", PAPER, "-Mode", mode)


@pytest.fixture(scope="module")
def built(world_copy, tmp_path_factory):
    """Two setups that every test copies: before the owner's first approval, and after it."""
    before = Setup(world_copy("fresh", tmp_path_factory.mktemp("before")))
    before.build()
    after = copy_of(before, tmp_path_factory.mktemp("after"))
    after.approve()
    return {"before": before, "after": after}


def copy_of(setup, folder):
    shutil.copytree(setup.world.root, folder, dirs_exist_ok=True)
    copy = Setup(World(folder, setup.world.marks))
    protect_copied_key(copy.vault / "gate" / "signing_key")
    copy.write_settings()
    return copy


@pytest.fixture
def setup(built, tmp_path):
    setup = copy_of(built["before"], tmp_path)
    yield setup
    assert len(setup.world.leaks()) == 0


@pytest.fixture
def approved(built, tmp_path):
    """The owner has approved the engine at the present commit."""
    setup = copy_of(built["after"], tmp_path)
    yield setup
    assert len(setup.world.leaks()) == 0


def test_a_whole_run(approved):
    setup = approved
    code, printed = setup.paper()
    assert code == 0, printed
    assert "Report released" in printed
    (path,) = setup.outbox.glob("*.json")
    report = from_bytes(path.read_bytes())
    assert report["commit"] == setup.git("rev-parse", "HEAD")
    assert report["status"] == "released"


def test_the_outbox_shows_the_day_and_not_the_time(setup):
    setup.outbox.mkdir()
    setup.approve()
    assert setup.paper()[0] == 0
    # Looked at before anything reads the files. Creation time is what only the launcher can set.
    times = {path.name: path.stat() for path in setup.outbox.iterdir()}
    folder = setup.outbox.stat()
    (name,) = [name for name in times if name.endswith(".json")]
    day = re.fullmatch(r"r-([0-9]{8})-[0-9]{3}\.json", name).group(1)
    midnight = datetime.strptime(day, "%Y%m%d").replace(tzinfo=timezone.utc).timestamp()
    assert len(times) == 2
    for found in times.values():
        assert (found.st_birthtime, found.st_mtime, found.st_atime) == (midnight, midnight, midnight)
    assert folder.st_mtime == midnight


def test_runs_are_numbered_and_a_number_is_never_used_twice(approved):
    setup = approved
    assert setup.paper()[0] == 0
    (first,) = setup.outbox.glob("*.json")
    shutil.rmtree(setup.vault / "work")  # the owner tidied up: the ledger still knows the run
    shutil.rmtree(setup.outbox)
    assert setup.paper()[0] == 0
    (second,) = setup.outbox.glob("*.json")
    assert second.stem != first.stem


def test_it_refuses_while_claude_runs(setup):
    setup.flag.touch()
    code, printed = setup.paper()
    assert code == 20
    assert "Claude" in printed
    assert not (setup.vault / "work").exists()


def test_it_stops_when_claude_starts_during_a_run(setup):
    case = setup.repository / "cases" / PAPER / "signal.py"
    case.write_text("def compute_signal(data):\n    while True:\n        pass\n", encoding="utf-8", newline="\n")
    setup.commit()
    setup.approve()

    def claude_starts():
        while not list(setup.vault.glob("work/*/signal")):
            time.sleep(0.2)
        setup.flag.touch()

    threading.Thread(target=claude_starts, daemon=True).start()
    assert setup.paper()[0] == 20
    assert not setup.outbox.exists()


class Watcher:
    """Notes when the outbox comes into being. It is made by the first thing written to it."""

    def __init__(self, setup):
        assert not setup.outbox.exists()
        self.outbox, self.seen, self.over = setup.outbox, None, False
        self.thread = threading.Thread(target=self.watch, daemon=True)
        self.thread.start()

    def watch(self):
        while self.seen is None and not self.over:
            if self.outbox.exists():
                self.seen = time.time()
            time.sleep(0.02)

    def first_seen(self):
        self.over = True
        self.thread.join()
        return self.seen


STEP_SIGNALS = {"released": "return data.wide('shrout')", "failed": "raise ValueError"}


@pytest.fixture(scope="module")
def timed(at_once, built, tmp_path_factory):
    setups = {name: copy_of(built["before"], tmp_path_factory.mktemp("timed")) for name in STEP_SIGNALS}

    def work(name):
        setup = setups[name]
        case = setup.repository / "cases" / PAPER / "signal.py"
        case.write_text(f"def compute_signal(data):\n    {STEP_SIGNALS[name]}\n", encoding="utf-8", newline="\n")
        setup.commit()
        setup.approve()
        setup.change_settings(run_whole_minutes=2, seconds_per_minute=5)
        watcher = Watcher(setup)
        code = setup.paper()[0]
        return setup, code, watcher.first_seen()

    return at_once(work, setups)


@pytest.mark.parametrize("name", STEP_SIGNALS)
def test_a_run_ends_on_a_whole_number_of_steps(timed, name):
    """Before: the time the drive was locked said to the second how long the paper's code took."""
    setup, code, _ = timed[name]
    assert code == {"released": 0, "failed": 11}[name]
    (temp,) = setup.vault.glob("work/*/temp")  # made just before the release program starts
    lasted = setup.vault.stat().st_mtime - temp.stat().st_birthtime  # the folder changed last when the vault was closed
    assert lasted > 9.9
    assert lasted % 10 < 2
    assert len(setup.world.leaks()) == 0


@pytest.mark.parametrize("name", STEP_SIGNALS)
def test_the_report_leaves_the_vault_on_a_whole_step(timed, name):
    """Before: the journal of the outbox's disk recorded the moment the paper's code was done."""
    setup, _, appeared = timed[name]
    (temp,) = setup.vault.glob("work/*/temp")
    waited = appeared - temp.stat().st_birthtime
    assert waited > 9.5
    assert (waited + 0.5) % 10 < 2.5


def test_it_also_stops_when_claude_starts_while_it_waits(approved):
    setup = approved
    setup.change_settings(seconds_per_minute=250)

    def claude_starts():
        while not list(setup.vault.glob("work/*/staged/*.sig")):
            time.sleep(0.2)
        setup.flag.touch()

    threading.Thread(target=claude_starts, daemon=True).start()
    begin = time.monotonic()
    assert setup.paper()[0] == 20
    assert time.monotonic() - begin < 120
    assert not setup.outbox.exists()  # the report was ready and is still in the vault


@pytest.mark.parametrize("value", [None, 0, 1.5, "soon"])
def test_the_length_of_a_step_must_be_set(setup, value):
    setup.change_settings(run_whole_minutes=value)
    assert setup.start("-Paper", PAPER)[0] == 23


def test_the_commit_runs_and_not_the_working_folder(approved):
    setup = approved
    (setup.repository / "cases" / PAPER / "signal.py").write_text("raise ValueError\n", encoding="utf-8")
    assert setup.paper()[0] == 0


ENGINE_FILES = [
    "pot/vault/release.py", "protocol/release_rules.yaml", "pot/new_module.py",
    "protocol/cost_rules.yaml", "protocol/rules_added_later.yaml", "protocol/more/rules.yaml",
]  # fmt: skip


@pytest.fixture(scope="module")
def changed_engines(at_once, built, tmp_path_factory):
    setups = {name: copy_of(built["after"], tmp_path_factory.mktemp("engine")) for name in ENGINE_FILES}

    def work(name):
        setup = setups[name]
        (setup.repository / name).parent.mkdir(exist_ok=True)
        with open(setup.repository / name, "a", encoding="utf-8", newline="\n") as file:
            file.write("# changed\n")
        setup.commit()
        code = setup.paper()[0]
        return setup, code, setup.outbox.exists(), setup.start("-Approve")

    return at_once(work, setups)


@pytest.mark.parametrize("name", ENGINE_FILES)
def test_an_engine_that_was_not_approved_does_not_run(changed_engines, name):
    setup, code, something_left, (approval, printed) = changed_engines[name]
    assert code == 21
    assert not something_left
    assert approval == 0
    assert name in printed
    assert len(setup.world.leaks()) == 0


def test_a_rule_file_that_is_gone_is_noticed(approved):
    setup = approved
    (setup.repository / "protocol" / "cost_rules.yaml").unlink()
    setup.commit()
    assert setup.paper()[0] == 21


def test_nothing_runs_before_the_first_approval(setup):
    assert setup.paper()[0] == 21


def test_a_changed_launcher_does_not_run(approved):
    setup = approved
    with open(setup.launcher, "a", encoding="utf-8", newline="\n") as file:
        file.write("# changed\n")
    assert setup.paper()[0] == 21
    assert setup.start("-Approve")[0] == 21


@pytest.mark.parametrize("line", ["docs export-ignore", "pot/__init__.py export-subst"])
def test_attributes_that_change_the_export_are_refused(setup, line):
    (setup.repository / ".gitattributes").write_text(f"* text=auto eol=lf\n{line}\n", encoding="utf-8", newline="\n")
    setup.commit()
    assert setup.start("-Approve")[0] == 22


def test_an_unknown_commit_or_paper_is_refused(approved):
    setup = approved
    assert setup.start("-Paper", PAPER, commit="no-such-commit")[0] == 22
    assert setup.start("-Paper", "no_such_paper")[0] == 22
    assert setup.start("-Paper", "Not A Paper")[0] == 23


def test_a_dry_run_refuses_the_settings_of_a_real_vault(setup):
    setup.change_settings(vault_file="C:\\no-such-file.vhdx", drive="Q:")
    assert setup.start("-Paper", PAPER)[0] == 23


def test_the_vault_is_closed_after_an_unexpected_error(approved):
    setup = approved
    (setup.vault / "gate" / "wall.lock.json").write_text("not json", encoding="utf-8")
    code, printed = setup.paper()
    assert code == 1
    assert printed.strip() == "Stopped by an unexpected error while checking the engine."
