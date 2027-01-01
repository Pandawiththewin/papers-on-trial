"""A complete fake setup in a temporary folder: vault, exported source, outbox, repository."""

import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from vault_keys import make_key

from pot.synth.canary import Marks, new_marks, write_canary_vault
from pot.vault.scan import scan_tree

REPO = Path(__file__).resolve().parents[1]
PAPER = "toy_momentum"
QUOTES_FROM = 197501  # the made-up files end in 1976, so closing quotes have to start early


@dataclass
class World:
    root: Path
    marks: Marks

    @property
    def vault(self) -> Path:
        return self.root / "vault"

    @property
    def source(self) -> Path:
        return self.vault / "source"

    @property
    def outbox(self) -> Path:
        return self.root / "outbox"

    @property
    def repository(self) -> Path:
        return self.root / "repository"

    def work(self, number=1) -> Path:
        return self.vault / "work" / f"r-20270203-{number:03d}"

    def run(self, mode="check", number=1, paper=PAPER) -> int:
        """One run and its report's way out, started the way the launcher does. Returns what the launcher would."""
        started = time.time()
        code = self.stage(mode, number, paper)
        if code not in (0, 10, 11):
            return code
        return self.send([number], started) or code

    def before(self, number=1) -> int:
        """The look at the repository before the first run of a session."""
        return self._start("before", self.vault, self.source, self.repository, f"r-20270203-{number:03d}")

    def stage(self, mode="check", number=1, paper=PAPER) -> int:
        """One run up to the signed report, which stays in the vault."""
        return self._start("stage", self.vault, self.source, paper, mode, f"r-20270203-{number:03d}", "a" * 40, "b" * 64)

    def send(self, numbers, started: float, step: float = 0.01) -> int:
        """Copy the reports of these runs to the outbox, a whole number of steps after the start."""
        run_ids = [f"r-20270203-{number:03d}" for number in numbers]
        return self._start("send", self.vault, self.source, self.outbox, self.repository, int(started * 1000), step, *run_ids)

    def _start(self, *arguments) -> int:
        """The release program must never print anything."""
        script = self.source / "pot" / "vault" / "run.py"
        command = [sys.executable, "-I", "-B", str(script), *map(str, arguments)]
        done = subprocess.run(command, capture_output=True, timeout=300, stdin=subprocess.DEVNULL)
        assert (len(done.stdout), len(done.stderr)) == (0, 0)
        return done.returncode

    def add_paper(self, paper: str) -> None:
        """The same case under another id."""
        for root in (self.source, self.repository):
            shutil.copytree(root / "cases" / PAPER, root / "cases" / paper)
            path = root / "cases" / paper / "spec.yaml"
            path.write_text(path.read_text(encoding="utf-8").replace(f"paper_id: {PAPER}", f"paper_id: {paper}"), encoding="utf-8")

    def set_signal(self, body: str, imports: str = "", paper: str = PAPER) -> None:
        """Replace the paper's code. body is the inside of compute_signal(data)."""
        text = f"{imports}\n\ndef compute_signal(data):\n    {body}\n"
        (self.source / "cases" / paper / "signal.py").write_text(text, encoding="utf-8")

    def set_spec(self, old: str, new: str) -> None:
        for root in (self.source, self.repository):
            path = root / "cases" / PAPER / "spec.yaml"
            text = path.read_text(encoding="utf-8")
            assert old in text
            path.write_text(text.replace(old, new), encoding="utf-8")

    def set_rule(self, name: str, value, file: str = "release_rules") -> None:
        path = self.source / "protocol" / f"{file}.yaml"
        text, changed = re.subn(rf"(?m)^{name}: \S+", f"{name}: {value}", path.read_text(encoding="utf-8"))
        assert changed == 1
        path.write_text(text, encoding="utf-8")

    def leaks(self) -> list:
        """Marked values anywhere except the vault."""
        return [finding for folder in (self.outbox, self.repository) if folder.exists()
                for finding in scan_tree(folder, self.marks, canaries_only=True)]


def make_world_folder(root: Path, n_stocks: int = 250, n_months: int = 160) -> World:
    """250 stocks from 1963 on: the toy case has at least 20 a side in all its own years, 1965 to 1975."""
    world = World(root, new_marks())
    write_canary_vault(world.vault, world.marks, quotes_from=QUOTES_FROM, n_stocks=n_stocks, n_months=n_months)
    ignore = shutil.ignore_patterns("__pycache__")
    for target in (world.source, world.repository):
        for folder in ("protocol", f"cases/{PAPER}"):
            shutil.copytree(REPO / folder, target / folder, ignore=ignore)
    shutil.copytree(REPO / "pot", world.source / "pot", ignore=ignore)
    key, signers = make_key(world.vault / "gate")
    signers.rename(world.vault / "gate" / "release_signers")
    shutil.copy(world.vault / "gate" / "release_signers", world.repository / "protocol" / "release_signers")
    world.set_rule("quote_era_start", QUOTES_FROM, "cost_rules")
    world.set_rule("lookahead_cuts", 1)  # each cut is one more run of the paper's code
    world.set_rule("separation_halves", 1)  # and each random split two more
    return world
