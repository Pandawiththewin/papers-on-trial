"""The closed schema: the only shape in which anything leaves the vault.

A report is refused unless every field is known, every string is a listed word
or matches a strict pattern, and every number is finite, bounded and already
rounded. The vault runs these checks before writing a report and the fetch tool
runs them again before copying it. Error messages name a field, never a value.
"""

import json
import math
import re
from itertools import groupby

from pot.vault.dates import midnight
from pot.vault.errors import AFTER_PAPER_CODE, ERROR_CLASSES, FRAME_BANDS, NO_HALVES, UNKNOWN

SCHEMA = "pot.report/1"
CHECK, SEALED = "check", "sealed"
RELEASED, REFUSED, ERROR = "released", "refused", "error"
REFUSALS = (
    "already_sealed",
    "case_code_rejected",
    "cost_concentrated",
    "differencing",
    "interior_gap",
    "lookahead_failed",
    "no_releasable_months",
    "not_stock_by_stock",
    "too_many_checks",
    "too_many_runs",
)
EARLY_STAGES = ("prepare", "load")  # the paper's code has not run yet
LATE_STAGES = ("signal", "lookahead", "portfolio", "gate")  # it has, so it may have chosen how the run fails
# The average number of stocks in a side leaves as one of these bands, by the smallest number in it.
STOCK_BANDS = {20: "20-49", 50: "50-99", 100: "100-199", 200: "200-499", 500: "500-999", 1000: "1000+"}
MAX_BYTES = 1_000_000

PAPER_ID = r"[a-z][a-z0-9_]{2,39}"
RUN_ID = r"r-20[0-9]{6}-[0-9]{3}"  # a date and a running number, never a time of day
COMMIT = r"[0-9a-f]{40}"
SHA256 = r"[0-9a-f]{64}"
VERSION = r"draft|[0-9]{1,2}\.[0-9]{1,2}"
SOURCE_FILE = r"pot(?:/[a-z0-9_]{1,40}){1,4}\.py"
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


def _run_id(value, where):
    _text(RUN_ID)(value, where)
    try:
        midnight(value)
    except ValueError:
        raise ReportError(f"field {where} is not allowed as given") from None


def _boolean(value, where):
    _need(isinstance(value, bool), where)


def _count(maximum: int, multiple: int = 1):
    def check(value, where):
        _need(type(value) is int and 0 <= value <= maximum and value % multiple == 0, where)

    return check


def _number(decimals: int, limit: float, lowest: float | None = None):
    lowest = -limit if lowest is None else lowest

    def check(value, where):
        _need(type(value) is float and math.isfinite(value) and lowest <= value <= limit, where)
        _need(round(value, decimals) == value, where)
        _need(value != 0.0 or math.copysign(1.0, value) > 0, where)  # the sign of a zero could say something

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
STATISTICS = {
    "mean": _or_none(RETURN),
    "t_plain": _or_none(_number(2, 1000.0)),
    "t_robust": _or_none(_number(2, 1000.0)),
}
# Which months are missing, and why, stays in the vault. Check mode gives two rounded counts; in sealed mode
# the series shows where it starts.
CHECK_WINDOW = _object(
    calendar_months=_count(2400),
    released_months=_count(2400, multiple=12),
    leading_months=_count(2400, multiple=12),
    **STATISTICS,
)
SEALED_WINDOW = _object(calendar_months=_count(2400), released_months=_count(2400), **STATISTICS)
# Trading costs, in sealed mode only: totals per block of months, and averages over each window.
COST_WINDOWS = ("own", "gap", "post")
TURNOVER = _number(4, 10.0, lowest=0.0)
SHARE = _number(2, 1.0, lowest=0.0)
COST_AVERAGES = _object(turnover_long=TURNOVER, turnover_short=TURNOVER, spread_paid=_or_none(_number(4, 1.0, lowest=0.0)))
COSTS = _object(
    blocks=_list_of(_object(first_month=_month, months=_count(2400), cost=_number(4, 1000.0, lowest=0.0)), 2400),
    windows=_object(**{name: _or_none(COST_AVERAGES) for name in COST_WINDOWS}),
    sources=_or_none(_object(quotes=SHARE, estimated=SHARE, filled=SHARE, table=SHARE)),
)
IDENTITY = {
    "schema": _word(SCHEMA),
    "status": _word(RELEASED, REFUSED, ERROR),
    "mode": _word(CHECK, SEALED),
    "paper_id": _text(PAPER_ID),
    "run_id": _run_id,
    "commit": _text(COMMIT),
    "wall_sha256": _text(SHA256),
    "rules_version": _text(VERSION),
}
RESULT = {
    "reproduces": _or_none(_boolean),
    "too_thin": _boolean,
    "stocks_long": _or_none(_word(*STOCK_BANDS.values())),
    "stocks_short": _or_none(_word(*STOCK_BANDS.values())),
}
BODIES = {
    (RELEASED, CHECK): _object(**IDENTITY, **RESULT, windows=_object(own=CHECK_WINDOW)),
    (RELEASED, SEALED): _object(
        **IDENTITY,
        **RESULT,
        windows=_object(own=SEALED_WINDOW, gap=SEALED_WINDOW, post=SEALED_WINDOW),
        series=_list_of(_object(month=_month, ret=RETURN), 2400),
        costs=COSTS,
    ),
    REFUSED: _object(**IDENTITY, refusal=_word(*REFUSALS)),
    (ERROR, "early"): _object(
        **IDENTITY,
        error=_object(
            stage=_word(*EARLY_STAGES),
            child_exit=_word("not_run"),
            error_class=_word(*ERROR_CLASSES),
            file=_text(f"{UNKNOWN}|{SOURCE_FILE}"),
            function=_text(FUNCTION),
            frames_in_repository=_word(*FRAME_BANDS),
            frames_elsewhere=_word(*FRAME_BANDS),
        ),
    ),
    (ERROR, "late"): _object(
        **IDENTITY,
        error=_object(stage=_word(*LATE_STAGES), error_class=_word(AFTER_PAPER_CODE, NO_HALVES)),
    ),
}


def _body(report: dict, status: str, mode: str):
    if status == RELEASED:
        return BODIES[status, mode]
    if status == ERROR:
        error = report.get("error")
        late = isinstance(error, dict) and error.get("stage") in LATE_STAGES
        return BODIES[status, "late" if late else "early"]
    return BODIES[status]


def released_by_window(report: dict) -> dict[str, list[int]]:
    """The months of a sealed report's series, window by window. The counts must add up to the series."""
    months, found = [row["month"] for row in report["series"]], {}
    for name in COST_WINDOWS:
        count = report["windows"][name]["released_months"]
        found[name], months = months[:count], months[count:]
    return found


def block_months(report: dict) -> list[tuple[int, ...]]:
    """The months of each cost block of a valid sealed report: the blocks cover the series one after the other."""
    months, found = [row["month"] for row in report["series"]], []
    for block in report["costs"]["blocks"]:
        found.append(tuple(months[: block["months"]]))
        months = months[block["months"] :]
    return found


def _validate_costs(report: dict) -> None:
    """The blocks are the calendar years of each window's released months, or the window as a whole."""
    costs = report["costs"]
    blocks = [(block["first_month"], block["months"]) for block in costs["blocks"]]
    for released in released_by_window(report).values():
        years = [list(year) for _, year in groupby(released, key=lambda month: month // 100)]
        expected = [(year[0], len(year)) for year in years]
        if blocks[: len(expected)] != expected:
            expected = [(released[0], len(released))]
        _need(blocks[: len(expected)] == expected, "costs.blocks")
        blocks = blocks[len(expected) :]
    _need(not blocks, "costs.blocks")
    averages = [window for window in costs["windows"].values() if window is not None]
    for window in averages:
        idle = window["turnover_long"] == window["turnover_short"] == 0.0
        _need(window["spread_paid"] is not None or idle, "costs.windows")
    if costs["sources"] is None:  # nothing was traded
        _need(all(block["cost"] == 0.0 for block in costs["blocks"]), "costs.sources")
        _need(all(window["spread_paid"] is None for window in averages), "costs.sources")
    else:  # four rounded shares may miss one by half a hundredth each
        _need(abs(sum(costs["sources"].values()) - 1.0) <= 0.02 + 1e-9, "costs.sources")


def validate(report) -> None:
    """Raise ReportError unless the report fits the schema and its counts add up."""
    _need(isinstance(report, dict), "report")
    status, mode = report.get("status"), report.get("mode")
    _word(RELEASED, REFUSED, ERROR)(status, "status")
    _word(CHECK, SEALED)(mode, "mode")
    _body(report, status, mode)(report, "report")
    if status == ERROR and report["error"]["stage"] in LATE_STAGES:
        _need(report["error"]["error_class"] == AFTER_PAPER_CODE or report["error"]["stage"] == "lookahead", "error.error_class")
    if status != RELEASED:
        return
    for name, window in report["windows"].items():
        spare = 11 if mode == CHECK else 0  # rounding may add up to this much
        used = window["released_months"] + window.get("leading_months", 0)
        _need(used <= window["calendar_months"] + spare, f"windows.{name}")
    if mode == SEALED:
        months = [row["month"] for row in report["series"]]
        _need(all(a < b for a, b in zip(months, months[1:])), "series")
        released = sum(window["released_months"] for window in report["windows"].values())
        _need(released == len(months), "series")
        _validate_costs(report)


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
