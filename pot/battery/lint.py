"""Static lint: a first filter for look-ahead, for looking at other stocks, and for comparing two companies'
accounts, in a case's signal.py.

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
# Across the columns of a table is across stocks. rank and the like take the direction as a plain argument too.
ACROSS = {1, -1, "columns"}
REDUCTIONS = {
    "all", "any", "count", "cummax", "cummin", "cumsum", "kurt", "max", "mean", "median", "min", "nunique", "prod",
    "rank", "sem", "skew", "std", "sum", "var",
}  # fmt: skip
SMALLEST_STOCK_NUMBER = 10_000  # permnos have five digits; a plain x[0] is usually a tuple or a list
FILE_LOADERS = {"load", "loadtxt", "genfromtxt", "fromfile", "memmap"}  # numpy's
LOOKS_BACK = {"shift", "diff", "pct_change"}  # each sets a row against an earlier one, whoever the company was then
ARITHMETIC = {"add", "sub", "mul", "div", "truediv", "pow", "radd", "rsub", "rmul", "rdiv", "rtruediv"}
ADVICE = {
    "accounts-shift": "use months_ago, as in data.accounts(item, months_ago=12): it is blank where the stock had another "
    "company then, and a shifted table is not",
}  # fmt: skip


@dataclass(frozen=True, order=True)
class Finding:
    line: int
    rule: str

    def text(self) -> str:
        advice = ADVICE.get(self.rule)
        return f"{self.rule} at line {self.line}" + (f" ({advice})" if advice else "")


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


def _constant(node):
    """The value of a plain number or text, also with a minus sign; None for anything else."""
    if _is_negative(node) and isinstance(node.operand, ast.Constant) and isinstance(node.operand.value, int):
        return -node.operand.value
    return node.value if isinstance(node, ast.Constant) and not isinstance(node.value, bool) else None


def _whole_numbers(node) -> list[int]:
    items = node.elts if isinstance(node, (ast.List, ast.Tuple)) else [node]
    return [value for value in map(_constant, items) if isinstance(value, int)]


def _looks_across(call: ast.Call) -> bool:
    if any(item.arg == "axis" and _constant(item.value) in ACROSS for item in call.keywords):
        return True
    reduces = isinstance(call.func, ast.Attribute) and call.func.attr.removeprefix("nan") in REDUCTIONS
    return reduces and any(_constant(argument) in ACROSS for argument in call.args)


def _subscript_rules(node: ast.Subscript):
    table = _name_of(node.value)
    columns = node.slice.elts[1] if isinstance(node.slice, ast.Tuple) and len(node.slice.elts) == 2 else None
    if table == "iloc" and _contains_negative(node.slice):
        yield "last-rows"
    if columns is not None and table in {"iloc", "iat"}:
        if not (isinstance(columns, ast.Slice) and columns.lower is columns.upper is columns.step is None):
            yield "other-stocks"
    elif columns is not None and table in {"loc", "at"}:
        if _whole_numbers(columns):
            yield "stock-number"
    elif table not in {"iloc", "iat", "loc", "at"}:
        if any(number >= SMALLEST_STOCK_NUMBER for number in _whole_numbers(node.slice)):
            yield "stock-number"


def _call_rules(call: ast.Call):
    name = _name_of(call.func)
    if _looks_across(call):
        yield "other-stocks"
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


def _same_shape_labels(tree) -> set[int]:
    """The nodes of x.columns in columns=x.columns or index=x.columns: a new table of the same shape."""
    return {
        id(item.value)
        for call in ast.walk(tree) if isinstance(call, ast.Call)
        for item in call.keywords
        if item.arg in ("columns", "index") and isinstance(item.value, ast.Attribute) and item.value.attr == "columns"
    }  # fmt: skip


def _node_rules(node, same_shape):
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
        if isinstance(node, ast.Attribute) and name == "columns" and id(node) not in same_shape:
            yield "other-stocks"
        if name in BACK_FILLS:
            yield "back-fill"
        if name in OUTSIDE_NAMES:
            yield "outside-access"
    elif isinstance(node, ast.Constant):
        if isinstance(node.value, str) and node.value in OUTSIDE_NAMES:  # x.agg("eval", ...) calls x.eval
            yield "outside-access"
    elif isinstance(node, ast.Subscript):
        yield from _subscript_rules(node)
    elif isinstance(node, ast.Slice):
        if node.step is not None and _is_negative(node.step):
            yield "time-reversal"
    elif isinstance(node, ast.Call):
        yield from _call_rules(node)


def _holds_accounts(node, names: set[str]) -> bool:
    """Whether this expression is a table made from data.accounts(...): directly, through one of names, or by simple steps."""
    if isinstance(node, ast.Name):
        return node.id in names
    if isinstance(node, ast.BinOp):
        return _holds_accounts(node.left, names) or _holds_accounts(node.right, names)
    if isinstance(node, ast.UnaryOp):
        return _holds_accounts(node.operand, names)
    if isinstance(node, (ast.NamedExpr, ast.Subscript)):
        return _holds_accounts(node.value, names)
    if isinstance(node, ast.IfExp):
        return _holds_accounts(node.body, names) or _holds_accounts(node.orelse, names)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        owner, method = node.func.value, node.func.attr
        if method == "accounts" or _holds_accounts(owner, names):
            return True
        takes_part = method in ARITHMETIC or (isinstance(owner, ast.Name) and owner.id in {"np", "numpy"})
        return takes_part and any(_holds_accounts(argument, names) for argument in node.args)
    return False


def _assignments(function):
    """(target, value) for every assignment in the function, with a, b = x, y taken apart."""
    for node in ast.walk(function):
        if isinstance(node, ast.Assign):
            pairs = [(target, node.value) for target in node.targets]
        elif isinstance(node, (ast.AnnAssign, ast.AugAssign, ast.NamedExpr)) and node.value is not None:
            pairs = [(node.target, node.value)]
        else:
            continue
        for target, value in pairs:
            if isinstance(target, ast.Tuple) and isinstance(value, ast.Tuple) and len(target.elts) == len(value.elts):
                yield from zip(target.elts, value.elts)
            else:
                yield target, value


def _accounts_shifts(function):
    """The lines that look back along a table of accounts by hand.

    A name counts as such a table if anything assigned to it in this function
    is one, whatever the order of the lines. Tables handed to another
    function, or kept in a list or a dict, are not followed.
    """
    assignments, names, known = list(_assignments(function)), set(), -1
    while len(names) > known:
        known = len(names)
        names |= {target.id for target, value in assignments if isinstance(target, ast.Name) and _holds_accounts(value, names)}
    for node in ast.walk(function):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in LOOKS_BACK:
            if _holds_accounts(node.func.value, names):
                yield node.lineno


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
    same_shape = _same_shape_labels(tree)
    found |= {Finding(line=node.lineno, rule=rule) for node in ast.walk(tree) for rule in _node_rules(node, same_shape)}
    functions = [statement for statement in tree.body if isinstance(statement, ast.FunctionDef)]
    found |= {Finding(line=line, rule="accounts-shift") for function in functions for line in _accounts_shifts(function)}
    return LintReport(tuple(sorted(found)))


def lint_case(case_dir) -> LintReport:
    return lint_source((Path(case_dir) / "signal.py").read_text(encoding="utf-8"))
