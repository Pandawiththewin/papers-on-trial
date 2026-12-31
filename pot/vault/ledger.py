"""The release ledger: which runs were started and what has already left the vault, paper by paper.

It holds the holdings behind each release, so it is licensed data and lives in
the vault only.
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from pot.vault.differencing import Release
from pot.vault.report import CHECK, SEALED, from_bytes, to_bytes


@dataclass(frozen=True)
class Entry:
    run_id: str
    mode: str
    report: bytes
    release: Release


class Ledger:
    """One folder per paper. In it, one folder per release with report.json and cells.npz,
    and the folder runs/ with one empty file per run that was started."""

    def __init__(self, folder):
        self.folder = Path(folder)

    def start(self, paper_id: str, run_id: str) -> None:
        """Record a run before anything else happens in it, so that no outcome goes uncounted."""
        folder = self.folder / paper_id / "runs"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / run_id).touch(exist_ok=False)

    def runs(self, paper_id: str) -> list[str]:
        """The ids of all runs started for a paper, whatever became of them."""
        return sorted(path.name for path in (self.folder / paper_id / "runs").glob("*"))

    def entries(self, paper_id: str) -> list[Entry]:
        found = []
        for path in sorted((self.folder / paper_id).glob("*/report.json")):
            data = path.read_bytes()
            report = from_bytes(data)
            with np.load(path.with_name("cells.npz"), allow_pickle=False) as saved:
                cells = pd.DataFrame({name: saved[name] for name in ("yyyymm", "permno", "weight")})
                release = Release(cells=cells, precision=float(saved["precision"]), monthly=report["mode"] == SEALED)
            found.append(Entry(report["run_id"], report["mode"], data, release))
        return found

    def all_entries(self) -> list[Entry]:
        """The releases of every paper: a reader can combine them all."""
        return [entry for folder in sorted(self.folder.glob("*")) for entry in self.entries(folder.name)]

    def add(self, report: dict, release: Release) -> bytes:
        """Record a release before it leaves. Returns the report's bytes."""
        data = to_bytes(report)
        folder = self.folder / report["paper_id"] / report["run_id"]
        folder.mkdir(parents=True)
        cells = {name: release.cells[name].to_numpy() for name in ("yyyymm", "permno", "weight")}
        np.savez_compressed(folder / "cells.npz", precision=release.precision, **cells)
        (folder / "report.json").write_bytes(data)
        return data

    def sealed(self, paper_id: str) -> Entry | None:
        return next((entry for entry in self.entries(paper_id) if entry.mode == SEALED), None)

    def checks(self, paper_id: str) -> list[Entry]:
        return [entry for entry in self.entries(paper_id) if entry.mode == CHECK]
