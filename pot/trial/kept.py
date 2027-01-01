"""The files of a case that the coder must not see, because they hold what the paper found."""

import ast
import re

TARGETS, DECISIONS, AGREEMENT, READINGS = "targets.yaml", "decisions.md", "agreement.yaml", "readings"
KEPT_FROM_CODER = (TARGETS, DECISIONS, AGREEMENT, READINGS)
LOADER = "load_targets"
# "readings" is also an ordinary word, so it counts only as a part of a path, or when it is the whole text.
NAMED = re.compile(
    "|".join(map(re.escape, (TARGETS, DECISIONS, AGREEMENT))) + rf"|^{READINGS}$|\b{READINGS}[/\\]|[/\\]{READINGS}\b", re.IGNORECASE
)


def _names_a_kept_file(node: ast.AST) -> bool:
    if isinstance(node, ast.Constant):
        text = node.value.decode("latin-1") if isinstance(node.value, bytes) else node.value
        return isinstance(text, str) and NAMED.search(text) is not None
    if isinstance(node, ast.alias):
        return LOADER in node.name.split(".")
    return LOADER in (getattr(node, "id", None), getattr(node, "attr", None))


def lines_that_name_kept_files(source: str) -> list[int]:
    """The lines of this code with a text that names a kept file, or with the name load_targets. Comments do not count."""
    return sorted({node.lineno for node in ast.walk(ast.parse(source)) if _names_a_kept_file(node)})
