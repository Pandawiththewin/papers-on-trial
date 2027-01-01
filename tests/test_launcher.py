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
        for name in ("release_rules.yaml", "cost_rules.yaml"):
            shutil.copy(self.world.source / "protocol" / name, self.repository / "protocol")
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

    def batch(self, *lines, extra=()):
        path = self.world.root / "batch.txt"
        path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")
        return self.start("-Batch", str(path), *extra)

    def write_case(self, paper, body):
        """The toy case under another id, with this signal. Approve afterwards only if the engine has changed."""
        folder = self.repository / "cases" / paper
        if paper != PAPER:
            shutil.copytree(self.repository / "cases" / PAPER, folder)
            spec = (folder / "spec.yaml").read_text(encoding="utf-8").replace(f"paper_id: {PAPER}", f"paper_id: {paper}")
            (folder / "spec.yaml").write_text(spec, encoding="utf-8", newline="\n")
        (folder / "signal.py").write_text(f"def compute_signal(data):\n    {body}\n", encoding="utf-8", newline="\n")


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


def test_a_finding_in_the_repository_stops_it_before_a_run_is_spent(approved):
    setup = approved
    (setup.repository / "notes.md").write_text("[ {} rows x {} columns ]\n".format(3219187, 12), encoding="utf-8", newline="\n")
    setup.commit()
    (setup.repository / "rows 93436.gz").write_bytes(b"x")  # not in the commit
    for start in (setup.paper, lambda: setup.batch(f"{PAPER} check", f"{PAPER} sealed")):
        code, printed = start()
        assert code == 14
        assert re.search(r"(?m)^1: printed-table \(1\) path [0-9a-f]{8} notes\.md$", printed)
        assert re.search(r"(?m)^2: data-file \(1\) path [0-9a-f]{8}$", printed)
        assert "93436" not in printed and "columns" not in printed and "3219187" not in printed
    assert not setup.outbox.exists()
    assert not list(setup.vault.glob("gate/ledger/*"))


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
    """Notes when the outbox comes into being, and calls note then. It is made by the first thing written to it."""

    def __init__(self, setup, note=lambda: None):
        assert not setup.outbox.exists()
        self.outbox, self.note, self.noted, self.seen, self.over = setup.outbox, note, None, None, False
        self.thread = threading.Thread(target=self.watch, daemon=True)
        self.thread.start()

    def watch(self):
        while self.seen is None and not self.over:
            if self.outbox.exists():
                self.seen, self.noted = time.time(), self.note()
            time.sleep(0.02)

    def first_seen(self):
        self.over = True
        self.thread.join()
        return self.seen


STEP_SIGNALS = {"released": "return data.wide('shrout')", "failed": "raise ValueError"}


def another_paper(setup):
    setup.write_case("another_paper", "return data.wide('shrout')")
    setup.commit()


def change_its_code(setup):
    (case,) = setup.vault.glob("work/*/source/cases/another_paper/signal.py")
    case.write_text("def compute_signal(data):\n    return data.wide('mthprc')\n", encoding="utf-8")


# What happens, and during which of the two runs of a batch.
DISTURBANCES = {
    "claude starts": (2, lambda setup: setup.flag.touch()),
    "the key is gone": (2, lambda setup: (setup.vault / "gate" / "signing_key").unlink()),
    "the code changes": (1, change_its_code),
    "the lock file is gone": (1, lambda setup: (setup.vault / "gate" / "wall.lock.json").unlink()),
}


def timed_run(name, setup):
    setup.write_case(PAPER, STEP_SIGNALS[name])
    setup.commit()
    setup.change_settings(run_whole_minutes=2, seconds_per_minute=5)
    watcher = Watcher(setup)
    code = setup.paper()[0]
    return setup, code, watcher.first_seen()


def whole_batch(_, setup):
    """Four runs in one session: released, failed, refused and released."""
    setup.write_case("a_failing_paper", "raise ValueError")
    setup.write_case("a_refused_paper", "return data.wide('mthret') - data.wide('mthret').mean()")
    setup.write_case("another_paper", "return data.wide('shrout')")
    setup.commit()
    setup.change_settings(run_whole_minutes=2, seconds_per_minute=5)
    watcher = Watcher(setup, lambda: len(list(setup.vault.glob("work/*/staged/*.sig"))))
    code, printed = setup.batch(f"{PAPER} check", "a_failing_paper check", "a_refused_paper sealed", "another_paper sealed")
    return setup, code, printed, watcher.first_seen(), watcher.noted


def disturbed_batch(name, setup):
    run, action = DISTURBANCES[name]
    another_paper(setup)
    if run == 1:
        setup.change_settings(run_whole_minutes=2, seconds_per_minute=5)

    def watch():
        while len(list(setup.vault.glob("work/*/signal"))) < run:
            time.sleep(0.05)
        action(setup)

    threading.Thread(target=watch, daemon=True).start()
    code, printed = setup.batch(f"{PAPER} check", "another_paper check")
    assert len(setup.world.leaks()) == 0
    return setup, code, printed


@pytest.fixture(scope="module")
def slow_runs(at_once, built, tmp_path_factory):
    """Runs that wait for a whole step spend most of their time waiting, so they all wait together."""
    works = {"batch": whole_batch} | dict.fromkeys(STEP_SIGNALS, timed_run) | dict.fromkeys(DISTURBANCES, disturbed_batch)
    setups = {name: copy_of(built["after"], tmp_path_factory.mktemp("slow")) for name in works}
    return at_once(lambda name: works[name](name, setups[name]), works)


@pytest.mark.parametrize("name", STEP_SIGNALS)
def test_a_run_ends_on_a_whole_number_of_steps(slow_runs, name):
    """Before: the time the drive was locked said to the second how long the paper's code took."""
    setup, code, _ = slow_runs[name]
    assert code == {"released": 0, "failed": 11}[name]
    (temp,) = setup.vault.glob("work/*/temp")  # made just before the release program starts
    lasted = setup.vault.stat().st_mtime - temp.stat().st_birthtime  # the folder changed last when the vault was closed
    assert lasted > 9.5  # the clock starts a moment before that folder is made
    assert (lasted + 0.5) % 10 < 2.5
    assert len(setup.world.leaks()) == 0


@pytest.mark.parametrize("name", STEP_SIGNALS)
def test_the_report_leaves_the_vault_on_a_whole_step(slow_runs, name):
    """Before: the journal of the outbox's disk recorded the moment the paper's code was done."""
    setup, _, appeared = slow_runs[name]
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


def reports(setup):
    found = [from_bytes(path.read_bytes()) for path in sorted(setup.outbox.glob("*.json"))]
    return [(report["paper_id"], report["mode"], report["status"]) for report in found]


def test_a_batch_runs_every_line(slow_runs):
    setup, code, printed, _, _ = slow_runs["batch"]
    assert code == 0, printed
    assert reports(setup) == [
        (PAPER, "check", "released"), ("a_failing_paper", "check", "error"),
        ("a_refused_paper", "sealed", "refused"), ("another_paper", "sealed", "released"),
    ]  # fmt: skip
    assert "a_failing_paper check: The run stopped with an error." in printed
    assert "The batch has finished." in printed
    assert len(setup.world.leaks()) == 0


def test_every_run_of_a_batch_is_recorded_like_a_single_one(slow_runs):
    setup = slow_runs["batch"][0]
    runs = {path.parent.parent.name: path.name for path in setup.vault.glob("gate/ledger/*/runs/*")}
    assert set(runs) == {PAPER, "a_failing_paper", "a_refused_paper", "another_paper"}
    ids = [path.stem for path in sorted(setup.outbox.glob("*.json"))]
    assert sorted(runs.values()) == ids
    assert [run_id[-3:] for run_id in ids] == ["002", "003", "004", "005"]  # 001 was the approval
    released = {path.parent.parent.name for path in setup.vault.glob("gate/ledger/*/*/report.json")}
    assert released == {PAPER, "another_paper"}


def test_the_reports_of_a_batch_leave_together_on_a_whole_step(slow_runs):
    setup, _, _, appeared, ready = slow_runs["batch"]
    assert ready == 4  # all reports were signed before the outbox came into being
    first = setup.vault / "work" / sorted(path.stem for path in setup.outbox.glob("*.json"))[0]
    started = (first / "temp").stat().st_birthtime
    for moment in (appeared, setup.vault.stat().st_mtime):
        assert moment - started > 9.5
        assert (moment - started + 0.5) % 10 < 2.5
    days = {path.stat().st_mtime for path in (*setup.outbox.iterdir(), setup.outbox)}
    assert len(days) == 1


BAD_LINES = {
    "another mode": ["toy_momentum check", "toy_momentum both"],
    "no mode": ["toy_momentum"],
    "capitals": ["Toy_momentum check"],
    "two spaces": ["toy_momentum  check"],
    "a space at the end": ["toy_momentum check "],
    "an empty line": ["toy_momentum check", "", "toy_momentum sealed"],
    "the same line twice": ["toy_momentum check", "toy_momentum check"],
    "a path": ["..\\toy_momentum check"],
    "nothing": [],
    "too many": [f"paper_{number} check" for number in range(51)],
}


@pytest.fixture(scope="module")
def bad_batches(at_once, built, tmp_path_factory):
    setups = {name: copy_of(built["after"], tmp_path_factory.mktemp("lines")) for name in BAD_LINES}
    return at_once(lambda name: (setups[name], *setups[name].batch(*BAD_LINES[name])), setups)


@pytest.mark.parametrize("name", BAD_LINES)
def test_a_batch_file_must_be_exactly_right(bad_batches, name):
    setup, code, printed = bad_batches[name]
    assert code == 27
    assert not any(line.strip() and line.strip() in printed for line in BAD_LINES[name])
    assert not list(setup.vault.glob("gate/ledger/*"))
    assert len(list(setup.vault.glob("work/*"))) == 1  # the approval's: the vault was not even opened


def test_a_batch_takes_no_paper_mode_or_approval(approved):
    for extra in (["-Paper", PAPER], ["-Mode", "check"], ["-Approve"]):
        assert approved.batch(f"{PAPER} check", extra=extra)[0] == 23


def test_an_unknown_paper_in_a_batch_stops_it_before_any_run(approved):
    assert approved.batch(f"{PAPER} check", "no_such_paper check")[0] == 22
    assert not list(approved.vault.glob("gate/ledger/*"))


def test_a_batch_stops_when_claude_starts(slow_runs):
    setup, code, _ = slow_runs["claude starts"]
    assert code == 20
    assert not setup.outbox.exists()


def test_a_run_that_leaves_nothing_does_not_hold_back_the_others(slow_runs):
    setup, code, printed = slow_runs["the key is gone"]
    assert code == 13
    assert reports(setup) == [(PAPER, "check", "released")]
    assert "another_paper check: Nothing left the vault." in printed


@pytest.mark.parametrize("name,expected", [("the code changes", 21), ("the lock file is gone", 1)])
def test_a_batch_that_cannot_go_on_stops_on_a_whole_step(slow_runs, name, expected):
    """Otherwise a paper's code could choose the moment at which the vault is locked."""
    setup, code, _ = slow_runs[name]
    assert code == expected
    first = min(setup.vault.glob("work/*/temp"), key=lambda path: path.stat().st_birthtime)
    lasted = setup.vault.stat().st_mtime - first.stat().st_birthtime
    assert lasted > 9.5
    assert (lasted + 0.5) % 10 < 2.5
    assert not setup.outbox.exists()
    assert len(list(setup.vault.glob("gate/ledger/*/runs/*"))) == 1
