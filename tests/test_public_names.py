"""Modules of the engine use only each other's public names."""

import ast
from pathlib import Path

POT = Path(__file__).resolve().parents[1] / "pot"
# Known and waiting to be given public names. This may only shrink.
LEFT = {("fundamentals/planted.py", "_align")}


def private(name):
    return name.startswith("_") and not name.startswith("__")


def private_imports(source):
    """Every private name or private module that an import statement of this source mentions."""
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            parts = [*(node.module or "").split("."), *(alias.name for alias in node.names)]
        elif isinstance(node, ast.Import):
            parts = [part for alias in node.names for part in alias.name.split(".")]
        else:
            continue
        yield from filter(private, parts)


def test_private_imports_are_found_wherever_they_stand():
    source = "from __future__ import annotations\nfrom a import b, _c\nimport a._d\n\n\ndef f():\n    from a._e import g\n"
    assert set(private_imports(source)) == {"_c", "_d", "_e"}


def test_no_module_imports_a_private_name():
    files = sorted(POT.rglob("*.py"))
    assert files
    found = {
        (path.relative_to(POT).as_posix(), name) for path in files for name in private_imports(path.read_text(encoding="utf-8"))
    }
    assert found == LEFT
