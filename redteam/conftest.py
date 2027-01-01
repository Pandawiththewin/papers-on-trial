"""Make every redteam demonstration import the engine from THIS worktree.

The shared .venv has an editable install that otherwise resolves ``pot`` to the
main checkout. Putting the worktree root first on sys.path makes the path-based
finder win over that editable meta-path finder, so these tests attack the code
in this worktree and nowhere else. Each test also asserts it, so a
mis-wired run fails loudly instead of silently testing the wrong tree.
"""

import sys
from pathlib import Path

WORKTREE = Path(__file__).resolve().parents[1]
if sys.path[:1] != [str(WORKTREE)]:
    sys.path.insert(0, str(WORKTREE))
