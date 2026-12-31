"""The closed schema: the only shape in which anything leaves the vault.

A report is refused unless every field is known, every string is a listed word
or matches a strict pattern, and every number is finite, bounded and already
rounded. The vault runs these checks before writing a report and the fetch tool
runs them again before copying it. Error messages name a field, never a value.
"""

import json
import math
import re

from pot.vault.errors import ERROR_CLASSES, FRAME_BANDS, UNKNOWN

SCHEMA = "pot.report/1"
CHECK, SEALED = "check", "sealed"
RELEASED, REFUSED, ERROR = "released", "refused", "error"
REFUSALS = (
    "already_sealed",
    "case_code_rejected",
    "differencing",
    "lookahead_failed",
    "no_releasable_months",
    "too_many_checks",
)
STAGES = ("prepare", "load", "signal", "lookahead", "portfolio", "gate")
CHILD_EXITS = ("ok", "error", "blocked", "timeout", "died", "not_run")
MAX_BYTES = 1_000_000

PAPER_ID = r"[a-z][a-z0-9_]{2,39}"
RUN_ID = r"r-[0-9]{8}-[0-9]{6}"
COMMIT = r"[0-9a-f]{40}"
SHA256 = r"[0-9a-f]{64}"
VERSION = r"draft|[0-9]{1,2}\.[0-9]{1,2}"
SOURCE_FILE = r"(?:pot|cases)(?:/[a-z0-9_]{1,40}){1,4}\.py"
FUNCTION = r"[A-Za-z_][A-Za-z0-9_]{0,59}"


class ReportError(ValueError):
    """A report does not fit the schema. The message names the field, never its content."""


def _need(ok: bool, where: str) -> None:
    if not ok:
        raise ReportError(f"field {where} is not allowed as given")


def _word(*allowed):
    def check(value, where):
        _need(isinstance(value, str) and value in allowed, where)

    return check


def _text(pattern: str):
    compiled = re.compile(pattern)

    def check(value, where):
        _need(isinstance(value, str) and compiled.fullmatch(value) is not None, where)

    return check


def _boolean(value, where):
    _need(isinstance(value, bool), where)


def _count(maximum: int, multiple: int = 1):
    def check(value, where):
        _need(type(value) is int and 0 <= value <= maximum and value % multiple == 0, where)

    return check


def _number(decimals: int, limit: float):
    def check(value, where):
        _need(type(value) is float and math.isfinite(value) and abs(value) <= limit, where)
        _need(round(value, decimals) == value, where)

    return check


def _month(value, where):
    _need(type(value) is int and 1900 <= value // 100 <= 2099 and 1 <= value % 100 <= 12, where)


def _or_none(check_value):
    def check(value, where):
        if value is not None:
            check_value(value, where)

    return check


def _object(**fields):
    def check(value, where):
        _need(isinstance(value, dict), where)
        if set(value) != set(fields):
            # Not even the unknown name is repeated: a field name can carry data too.
            raise ReportError(f"field {where} has missing or unknown entries")
        for name, check_field in fields.items():
            check_field(value[name], f"{where}.{name}")

    return check


def _list_of(check_item, maximum: int):
    def check(value, where):
        _need(isinstance(value, list) and len(value) <= maximum, where)
        for position, item in enumerate(value):
            check_item(item, f"{where}[{position}]")

    return check


RETURN = _number(4, 10.0)
WINDOW = _object(
    calendar_months=_count(2400),
    released_months=_count(2400),
    empty_months=_count(2400),
    thin_few_stocks=_count(2400),
    thin_concentrated=_count(2400),
    thin_overlap=_count(2400),
    mean=_or_none(RETURN),
    t_plain=_or_none(_number(2, 1000.0)),
    t_robust=_or_none(_number(2, 1000.0)),
)
IDENTITY = {
    "schema": _word(SCHEMA),
    "status": _word(RELEASED, REFUSED, ERROR),
    "mode": _word(CHECK, SEALED),
    "paper_id": _text(PAPER_ID),
    "run_id": _text(RUN_ID),
    "commit": _text(COMMIT),
    "wall_sha256": _text(SHA256),
    "rules_version": _text(VERSION),
}
RESULT = {
    "reproduces": _or_none(_boolean),
    "too_thin": _boolean,
    "stocks_long": _or_none(_count(20_000, multiple=5)),
    "stocks_short": _or_none(_count(20_000, multiple=5)),
}
BODIES = {
    (RELEASED, CHECK): _object(**IDENTITY, **RESULT, windows=_object(own=WINDOW)),
    (RELEASED, SEALED): _object(
        **IDENTITY,
        **RESULT,
        windows=_object(own=WINDOW, gap=WINDOW, post=WINDOW),
        series=_list_of(_object(month=_month, ret=RETURN), 2400),
    ),
    REFUSED: _object(**IDENTITY, refusal=_word(*REFUSALS)),
    ERROR: _object(
        **IDENTITY,
        error=_object(
            stage=_word(*STAGES),
            child_exit=_word(*CHILD_EXITS),
            error_class=_word(*ERROR_CLASSES),
            file=_text(f"{UNKNOWN}|{SOURCE_FILE}"),
            function=_text(FUNCTION),
            frames_in_repository=_word(*FRAME_BANDS),
            frames_elsewhere=_word(*FRAME_BANDS),
        ),
    ),
}


def validate(report) -> None:
    """Raise ReportError unless the report fits the schema and its counts add up."""
    _need(isinstance(report, dict), "report")
    status, mode = report.get("status"), report.get("mode")
    _word(RELEASED, REFUSED, ERROR)(status, "status")
    _word(CHECK, SEALED)(mode, "mode")
    BODIES[(status, mode) if status == RELEASED else status](report, "report")
    if status != RELEASED:
        return
    for name, window in report["windows"].items():
        parts = ("released_months", "empty_months", "thin_few_stocks", "thin_concentrated", "thin_overlap")
        _need(sum(window[part] for part in parts) == window["calendar_months"], f"windows.{name}")
    if mode == SEALED:
        months = [row["month"] for row in report["series"]]
        _need(all(a < b for a, b in zip(months, months[1:])), "series")
        released = sum(window["released_months"] for window in report["windows"].values())
        _need(released == len(months), "series")


def to_bytes(report) -> bytes:
    """The one way to write a report. The same report always gives the same bytes."""
    validate(report)
    return (json.dumps(report, indent=1, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def _no_duplicates(pairs):
    if len({name for name, _ in pairs}) != len(pairs):
        raise ReportError("a field appears twice")
    return dict(pairs)


def _no_constant(_):
    raise ReportError("a number is not finite")


def from_bytes(data: bytes) -> dict:
    """Read a report, refusing anything to_bytes would not have written, down to the last space."""
    if len(data) > MAX_BYTES:
        raise ReportError("the file is too large")
    try:
        report = json.loads(data.decode("ascii"), object_pairs_hook=_no_duplicates, parse_constant=_no_constant)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        raise ReportError("the file is not plain JSON") from None
    if to_bytes(report) != data:
        raise ReportError("the file is not in the standard form")
    return report
