"""FINDING 3 (robustness / availability, not a leak): the release step rescans the
WHOLE repository with the generic content rules on every real run, so one benign
committed file that happens to match a rule blocks every release.

`pot.vault.run._send` ends a session with `scan_tree(repository, marks)`. On a
real (non-drill) vault `_marks(vault)` is None, so `scan_tree(repository, None)`
runs the generic rules (printed-table, cusips, identifier-header rows, data-file)
over the entire public repository. Any hit makes `_send` return EXIT_SCAN_FINDING
(12) -> the launcher prints "STOP: the scanner found something ... Do not start
Claude", and NO report leaves -- even though the finding is an ordinary repo file
and nothing licensed leaked.

The repository is clean today (CI runs `pot scan .`), but release availability is
now coupled to the cleanliness of the entire growing repo (docs, the paper-list
CSVs, future fixtures). A single pasted pandas repr in a markdown note, or three
valid-check-digit CUSIP-looking tokens in a data note, is enough to wedge the
pipeline for the owner during a real run.

A fix must scope the release-time scan to what the run actually produced (the
outbox files it just wrote, plus `results/released`), not the whole repository;
repo-wide cleanliness belongs to CI, not to every release. i.e. planting a benign
matching file below should stop turning a clean scan into a finding.
"""

import re
from pathlib import Path

import pot
from pot.vault.scan import scan_tree

WORKTREE = Path(pot.__file__).resolve().parents[1] == Path(__file__).resolve().parents[1]  # the engine beside this folder


def test_attacks_this_worktree():
    assert WORKTREE, f"pot resolved to the wrong tree: {pot.__file__}"


def test_a_benign_committed_file_makes_the_real_run_repo_scan_flag_a_finding(tmp_path):
    repo = tmp_path / "repo"
    (repo / "docs").mkdir(parents=True)
    # A harmless note that quotes a pandas repr footer -- no licensed data at all.
    (repo / "docs" / "data-notes.md").write_text(
        "We profiled the monthly file and it printed\n\n" + "[ {} rows x {} columns ]".format(3219187, 12) + "\n\nas expected.\n",
        encoding="utf-8",
    )
    # A real run's _send calls scan_tree(repository, marks=None): generic rules run.
    findings = scan_tree(repo, None)
    # CURRENT behaviour: the benign note is a finding -> _send would return
    # EXIT_SCAN_FINDING and the launcher would block the release. A fix should
    # not let an unrelated repo file gate releases, so this list should be empty.
    assert [(f.rule, f.count) for f in findings] == [("printed-table", 1)]
