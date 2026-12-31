"""Static lint: a first filter for look-ahead patterns in a case's signal.py.

It reads the code without running it. It has false positives by design, and
it is easy to get past on purpose; the tests that run the code are the real
check. Findings carry a rule id and a line number, never code or data.
"""

import ast
from dataclasses import dataclass
from pathlib import Path

ALLOWED_IMPORTS = {"pot.api", "numpy", "pandas", "math"}
BACK_FILLS = {"bfill", "backfill", "interpolate"}
LAST_ROWS = {"tail", "last"}
OUTSIDE_NAMES = {
    "open", "eval", "exec", "compile", "__import__", "globals", "locals", "getattr", "setattr",
    "os", "sys", "pathlib", "subprocess", "socket", "requests", "urllib",
    "builtins", "__builtins__", "ctypes", "ctypeslib", "importlib", "mmap", "shutil", "sqlite3", "winreg",
    "import_optional_dependency",  # pandas' own importer: it hands out any module
    "vars", "dir", "delattr", "operator", "inspect",  # reach things by a name in a string
    "io", "core", "compat", "util", "testing", "f2py",  # inner parts of pandas and numpy, with other modules inside
    "query",  # runs code written in a string, where these rules cannot see it
}  # fmt: skip
FILE_LOADERS = {"load", "loadtxt", "genfromtxt", "fromfile", "memmap"}  # numpy's


@dataclass(frozen=True, order=True)
class Finding:
    line: int
    rule: str


@dataclass(frozen=True)
class LintReport:
    findings: tuple[Finding, ...]

    @property
    def passed(self) -> bool:
        return not self.findings


def _is_negative(node) -> bool:
    """True for anything written with a leading minus sign, such as -1 or -lag."""
    return isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub)


def _contains_negative(node) -> bool:
    return any(_is_negative(part) for part in ast.walk(node))


def _name_of(node) -> str | None:
    """The last part of a plain or dotted name."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _argument(call: ast.Call, position: int, keyword: str):
    for item in call.keywords:
        if item.arg == keyword:
            return item.value
    return call.args[position] if len(call.args) > position else None


def _is_plain_constant(node) -> bool:
    if isinstance(node, ast.Tuple):
        return all(_is_plain_constant(item) for item in node.elts)
    if _is_negative(node):
        node = node.operand
    return isinstance(node, ast.Constant) and isinstance(node.value, (int, float, str))


def _module_level_ok(statement, position: int) -> bool:
    if isinstance(statement, (ast.Import, ast.ImportFrom, ast.FunctionDef)):
        return True
    if isinstance(statement, ast.Expr):
        return position == 0 and isinstance(statement.value, ast.Constant) and isinstance(statement.value.value, str)
    if isinstance(statement, ast.Assign):
        return all(isinstance(target, ast.Name) for target in statement.targets) and _is_plain_constant(statement.value)
    if isinstance(statement, ast.AnnAssign):
        return isinstance(statement.target, ast.Name) and statement.value is not None and _is_plain_constant(statement.value)
    return False


def _import_ok(node) -> bool:
    if isinstance(node, ast.Import):
        return all(alias.name in ALLOWED_IMPORTS for alias in node.names)
    if node.level:
        return False
    if node.module == "pot":
        return all(alias.name == "api" for alias in node.names)
    return node.module in ALLOWED_IMPORTS and not any(alias.name in OUTSIDE_NAMES for alias in node.names)


def _call_rules(call: ast.Call):
    name = _name_of(call.func)
    if name == "shift":
        periods = _argument(call, 0, "periods")
        if periods is not None and _contains_negative(periods):
            yield "negative-shift"
    if name == "rolling":
        center = _argument(call, 2, "center")
        if center is not None and not (isinstance(center, ast.Constant) and not center.value):
            yield "centred-window"
    if name in LAST_ROWS:
        yield "last-rows"
    if name is not None and (name.startswith("read_") or name in FILE_LOADERS):
        yield "outside-access"
    for item in call.keywords:
        if item.arg == "method" and isinstance(item.value, ast.Constant) and item.value.value in BACK_FILLS:
            yield "back-fill"


def _node_rules(node):
    if isinstance(node, (ast.Import, ast.ImportFrom)) and not _import_ok(node):
        yield "import"
    elif isinstance(node, (ast.Global, ast.Nonlocal)):
        yield "global-state"
    elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
        defaults = list(node.args.defaults) + [d for d in node.args.kw_defaults if d is not None]
        if not all(_is_plain_constant(d) or (isinstance(d, ast.Constant) and d.value is None) for d in defaults):
            yield "mutable-default"
    elif isinstance(node, (ast.Name, ast.Attribute)):
        name = _name_of(node)
        if isinstance(node, ast.Attribute) and name.startswith("_"):
            yield "private-access"
        if name in BACK_FILLS:
            yield "back-fill"
        if name in OUTSIDE_NAMES:
            yield "outside-access"
    elif isinstance(node, ast.Constant):
        if isinstance(node.value, str) and node.value in OUTSIDE_NAMES:  # x.agg("eval", ...) calls x.eval
            yield "outside-access"
    elif isinstance(node, ast.Subscript):
        if _name_of(node.value) == "iloc" and _contains_negative(node.slice):
            yield "last-rows"
    elif isinstance(node, ast.Slice):
        if node.step is not None and _is_negative(node.step):
            yield "time-reversal"
    elif isinstance(node, ast.Call):
        yield from _call_rules(node)


def lint_source(source: str) -> LintReport:
    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        return LintReport((Finding(line=error.lineno or 0, rule="syntax"),))
    found = {
        Finding(line=statement.lineno, rule="module-level")
        for position, statement in enumerate(tree.body)
        if not _module_level_ok(statement, position)
    }
    found |= {Finding(line=node.lineno, rule=rule) for node in ast.walk(tree) for rule in _node_rules(node)}
    return LintReport(tuple(sorted(found)))


def lint_case(case_dir) -> LintReport:
    return lint_source((Path(case_dir) / "signal.py").read_text(encoding="utf-8"))
