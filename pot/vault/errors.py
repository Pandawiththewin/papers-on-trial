"""Error reports without values.

Messages from pandas, numpy and KeyError routinely quote cell values, so a
message, a traceback or a line of source never leaves the vault. What leaves is
an exception class from a fixed list, a repository file and function that existed
before the run started, and banded frame counts.

Even that is only for failures before the paper's code has run. Code that saw
the data can choose which error it raises, and so spell out a value. From then
on a report says AFTER_PAPER_CODE and the stage, and nothing else.

It happens in two steps. describe() runs where the error happened and makes a
private note; the paper's process writes its own into the vault, for the owner.
sanitise() runs in the release program and believes nothing in a note: every
string is looked up in a list made at the start of the run, or dropped.
"""

import ast
import traceback
from pathlib import Path

BUILTIN_CLASSES = (
    "ArithmeticError", "AssertionError", "AttributeError", "EOFError", "Exception", "FileExistsError",
    "FileNotFoundError", "FloatingPointError", "ImportError", "IndexError", "IndentationError", "KeyError",
    "KeyboardInterrupt", "LookupError", "MemoryError", "ModuleNotFoundError", "NameError", "NotImplementedError",
    "OSError", "OverflowError", "PermissionError", "RecursionError", "RuntimeError", "StopIteration", "SyntaxError",
    "SystemExit", "TimeoutError", "TypeError", "UnboundLocalError", "UnicodeDecodeError", "UnicodeEncodeError",
    "ValueError", "ZeroDivisionError",
)  # fmt: skip
OTHER_CLASSES = {
    "numpy.linalg.LinAlgError": "LinAlgError",
    "pandas.errors.EmptyDataError": "EmptyDataError",
    "pandas.errors.MergeError": "MergeError",
    "pandas.errors.ParserError": "ParserError",
    "pot.battery.separate.CannotBeHalved": "CannotBeHalved",
    "pot.costs.quotes.QuoteError": "QuoteError",
    "pot.data.contract.ContractError": "ContractError",
    "pot.trial.spec.SpecError": "SpecError",
    "pot.vault.release.GateError": "GateError",
    "pot.vault.report.ReportError": "ReportError",
    "pot.vault.sign.SignatureError": "SignatureError",
}
PUBLIC_NAMES = {f"builtins.{name}": name for name in BUILTIN_CLASSES} | OTHER_CLASSES
UNLISTED = "unlisted"
ERROR_CLASSES = tuple(sorted(PUBLIC_NAMES.values())) + (UNLISTED,)
UNKNOWN = "unknown"
AFTER_PAPER_CODE = "failed_after_paper_code"
NO_HALVES = "CannotBeHalved"  # also from then on: drawing the halves is the release program's work, not the paper's
FRAME_BANDS = ("0", "1-5", "6+")


def describe(error: BaseException) -> dict:
    """A private note about an error: class names, and file, line and function of each frame. No message."""
    # A class made while the code runs may have no module at all.
    classes = [f"{getattr(cls, '__module__', '')}.{cls.__qualname__}" for cls in type(error).__mro__]
    frames = [[frame.filename, frame.lineno, frame.name] for frame in traceback.extract_tb(error.__traceback__)]
    return {"classes": classes, "frames": frames}


def source_map(root, folders) -> dict:
    """Every Python file under the given folders, with the line span of each function in it.

    Make this before any per-paper code runs, so files that code creates are unknown.
    """
    root = Path(root)
    known = {}
    for folder in folders:
        for path in sorted((root / folder).rglob("*.py")):
            spans = {}
            text = path.read_text(encoding="utf-8")
            try:
                tree = ast.parse(text)
            except SyntaxError:
                tree = ast.Module(body=[], type_ignores=[])
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    spans.setdefault(node.name, []).append((node.lineno, node.end_lineno))
            known[path.relative_to(root).as_posix()] = spans
    return known


def band(count: int) -> str:
    return "0" if count == 0 else "1-5" if count <= 5 else "6+"


def _class_name(classes) -> str:
    """The first listed class among the error's own class and its parents."""
    for name in classes if isinstance(classes, list) else []:
        if isinstance(name, str) and name in PUBLIC_NAMES:
            return PUBLIC_NAMES[name]
    return UNLISTED


def _locate(frame, root: Path, known: dict):
    """(file, function) of a frame in a known file, or None. The function is dropped unless the
    line lies inside a function of that name, so a made-up frame cannot carry a made-up name."""
    if not (isinstance(frame, list) and len(frame) == 3):
        return None
    filename, line, function = frame
    if not isinstance(filename, str) or type(line) is not int or not isinstance(function, str):
        return None
    try:
        file = Path(filename).resolve().relative_to(root).as_posix()
    except (ValueError, OSError):
        return None
    if file not in known:
        return None
    inside = any(first <= line <= last for first, last in known[file].get(function, []))
    return file, function if inside else UNKNOWN


def sanitise(note, root, known: dict) -> dict:
    """The part of a note that may leave the vault. Anything unexpected becomes "unlisted" or "unknown"."""
    note = note if isinstance(note, dict) else {}
    frames = note.get("frames")
    frames = frames if isinstance(frames, list) else []
    root = Path(root).resolve()
    located = [place for place in (_locate(frame, root, known) for frame in frames) if place]
    file, function = located[-1] if located else (UNKNOWN, UNKNOWN)
    return {
        "error_class": _class_name(note.get("classes")),
        "file": file,
        "function": function,
        "frames_in_repository": band(len(located)),
        "frames_elsewhere": band(len(frames) - len(located)),
    }
