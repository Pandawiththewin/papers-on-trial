"""The public record of a market result: the only shape in which anything about a real run is published.

There are four kinds, all under results/released/market/. Each paper has a folder with its check runs
(check-1.json to check-3.json) and then either sealed.json or not_tested.json. all.json holds what is known only
when the papers are judged together.

A record holds no return of a day, a month or a year, of the strategy or of its benchmark. In the months in which a
strategy holds the market its return is the source's own figure, and the sources do not allow their data to be
passed on. The only returns are averages over a whole window and sums over blocks of five calendar years or more.
"""

import json
import math
import re
from pathlib import Path

import yaml

from pot.stats.verdict import LABELS, NO_PROFIT_AFTER_COSTS

FOLDER = Path("results") / "released" / "market"
SCHEMA = "pot.market/1"
PRACTICE_SCHEMA = "pot.market-practice/1"  # nothing that reads public records accepts it
CHECK, SEALED, NOT_TESTED, JOINT = "check", "sealed", "not_tested", "joint"
SEALED_FILE, NOT_TESTED_FILE, JOINT_FILE = "sealed.json", "not_tested.json", "all.json"
FALLBACK_RULE = Path(__file__).resolve().parents[2] / "protocol" / "fallback_rule.yaml"
WINDOWS = ("own", "gap", "post")
MIN_BLOCK_YEARS = 5
OUTCOMES = tuple(outcome for outcome in LABELS if outcome != NO_PROFIT_AFTER_COSTS)
CHECKS_FAILED, DATA_MISSING, TOO_FEW_CHANGES, OTHER = "checks_failed", "data_missing", "too_few_changes", "other"
WHY = (CHECKS_FAILED, DATA_MISSING, TOO_FEW_CHANGES, OTHER)
COMPARED = ("pass", "marginal", "fail", "not_comparable")
ACCEPTED = ("pass", "marginal")  # the paper is matched, or approximately matched
STAT_DECIMALS = 8  # averages, standard errors and t-statistics, so that the outcome can be worked out again
SUM_DECIMALS = 4

PAPER_ID = r"[a-z][a-z0-9_]{2,39}"
SHA256 = r"[0-9a-f]{64}"


class RecordError(ValueError):
    """A record does not fit the format. The message names the field, never its content."""


def max_check_runs(path=FALLBACK_RULE) -> int:
    """How many check runs a paper may have, as protocol/fallback_rule.yaml says."""
    number = yaml.safe_load(Path(path).read_text(encoding="utf-8"))["max_check_runs"]
    if type(number) is not int or number < 1:
        raise ValueError("max_check_runs in protocol/fallback_rule.yaml must be a whole number, one or more")
    return number


MAX_CHECKS = max_check_runs()


def _need(ok: bool, where: str) -> None:
    if not ok:
        raise RecordError(f"field {where} is not allowed as given")


def _word(*allowed):
    return lambda value, where: _need(isinstance(value, str) and value in allowed, where)


def _text(pattern: str):
    return lambda value, where: _need(isinstance(value, str) and re.fullmatch(pattern, value) is not None, where)


def _flag(value, where):
    _need(isinstance(value, bool), where)


def _count(maximum: int = 100_000):
    return lambda value, where: _need(type(value) is int and 0 <= value <= maximum, where)


def _year(value, where):
    _need(type(value) is int and 1800 <= value <= 2099, where)


def _month(value, where):
    _need(type(value) is int and 1800 <= value // 100 <= 2099 and 1 <= value % 100 <= 12, where)


def _number(decimals: int = STAT_DECIMALS, limit: float = 10_000.0):
    def check(value, where):
        _need(type(value) is float and math.isfinite(value) and abs(value) <= limit, where)
        _need(round(value, decimals) == value, where)

    return check


def _or_none(check):
    return lambda value, where: None if value is None else check(value, where)


def _object(**fields):
    def check(value, where):
        _need(isinstance(value, dict), where)
        if set(value) != set(fields):
            raise RecordError(f"field {where} has missing or unknown entries")
        for name, check_field in fields.items():
            check_field(value[name], f"{where}.{name}")

    return check


def _list(check_item, maximum: int, minimum: int = 0):
    def check(value, where):
        _need(isinstance(value, list) and minimum <= len(value) <= maximum, where)
        for place, item in enumerate(value):
            check_item(item, f"{where}[{place}]")

    return check


def _hashes(value, where):
    _need(isinstance(value, dict) and {"spec.yaml", "signal.py", "targets.yaml"} <= set(value) <= {"spec.yaml", "signal.py", "targets.yaml", "paper.yaml"}, where)
    for digest in value.values():
        _text(SHA256)(digest, where)


STATISTICS = {
    "first_month": _or_none(_month),
    "last_month": _or_none(_month),
    "months": _count(2400),
    "mean": _or_none(_number()),
    "se_robust": _or_none(_number()),
    "t_plain": _or_none(_number()),
    "t_robust": _or_none(_number()),
}
TRADING = {"periods": _count(), "position_changes": _count(), "turnover": _or_none(_number()), "break_even_one_way": _or_none(_number())}
COMPARISON = _object(
    verdict=_word(*COMPARED), mean_ratio=_or_none(_number(2)), t_ratio=_or_none(_number(2)), reason=_text(r"[ -~]{1,200}")
)
LOOKAHEAD = _list(_object(name=_word("lint", "truncation", "poison", "frozen"), result=_word("pass")), 4, 3)
_COMMON = {
    "schema": _word(SCHEMA, PRACTICE_SCHEMA),
    "protocol_version": _text(r"v[0-9]{1,2}\.[0-9]{1,2}|draft"),
    "commit": _text(r"[0-9a-f]{40}"),
    "ran": _text(r"20[0-9]{2}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])"),
}
_RUN = {
    **_COMMON,
    "paper_id": _text(PAPER_ID),
    "frozen": _hashes,
    "years": _object(sample_start=_year, sample_end=_year, publication=_year),
    "sources": _list(
        _object(
            source=_text(r"[a-z0-9_]{2,40}"), file=_text(r"[A-Za-z0-9_.-]{1,80}"), sha256=_text(SHA256), size=_count(1_000_000_000),
            downloaded=_text(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z"),
        ), 200, 1,
    ),
    "built_on": _list(_text(r"[ -~]{3,120}"), 20, 1),
    "lookahead": LOOKAHEAD,
    "comparison": COMPARISON,
}  # fmt: skip
_BLOCK = _object(first_year=_year, last_year=_year, months=_count(2400), sum=_number(SUM_DECIMALS))
_ADJUSTED = _object(**dict.fromkeys(("p", "bh", "by", "holm", "bootstrap"), _or_none(_number())))
_INTERVAL = _or_none(_object(mean=_number(), low=_number(), high=_number()))
SHAPES = {
    CHECK: _object(kind=_word(CHECK), number=_count(MAX_CHECKS), passed=_flag, own=_object(**STATISTICS), **_RUN),
    SEALED: _object(
        kind=_word(SEALED),
        windows=_object(**dict.fromkeys(WINDOWS, _object(**STATISTICS, **TRADING))),
        blocks=_list(_BLOCK, 60),
        series_sha256=_text(SHA256),
        **_RUN,
    ),
    NOT_TESTED: _object(kind=_word(NOT_TESTED), paper_id=_text(PAPER_ID), why=_word(*WHY), reason=_text(r"[ -~]{10,400}"), **_COMMON),
    JOINT: _object(
        kind=_word(JOINT),
        records=_list(_object(paper_id=_text(PAPER_ID), file=_word(SEALED_FILE, NOT_TESTED_FILE), sha256=_text(SHA256)), 100, 1),
        results=_list(
            _object(paper_id=_text(PAPER_ID), outcome=_word(*OUTCOMES), reason=_word("", "not_reproduced", "short_record", "weaker", "inconclusive"),
                    still_works=_ADJUSTED, decline=_ADJUSTED, robust=_or_none(_flag)), 100,
        ),
        pooled=_or_none(_object(level=_number(), papers=_object(**dict.fromkeys(WINDOWS, _count(100))), **dict.fromkeys(WINDOWS, _INTERVAL))),
        **_COMMON,
    ),
}  # fmt: skip


def rounded(value: float | None, decimals: int = STAT_DECIMALS) -> float | None:
    """A rounded number, never minus zero; None where there is none."""
    return None if value is None or not math.isfinite(value) else round(float(value), decimals) + 0.0


def _check_window(window: dict, where: str) -> None:
    first, last, months = window["first_month"], window["last_month"], window["months"]
    _need((first is None) == (last is None) == (months == 0), where)
    if months:
        _need((last // 100 - first // 100) * 12 + last % 100 - first % 100 + 1 == months, where)


def _check_blocks(blocks: list[dict]) -> None:
    """Every block covers five calendar years or more, and they follow each other without a gap."""
    for place, block in enumerate(blocks):
        where, years = f"blocks[{place}]", block["last_year"] - block["first_year"] + 1
        _need(years >= MIN_BLOCK_YEARS and (years - 1) * 12 < block["months"] <= years * 12, where)
        _need(place == 0 or block["first_year"] == blocks[place - 1]["last_year"] + 1, where)


def validate(record) -> None:
    _need(isinstance(record, dict) and record.get("kind") in SHAPES, "kind")
    SHAPES[record["kind"]](record, record["kind"])
    if record["kind"] == CHECK:
        _need(record["number"] >= 1, "number")
        _check_window(record["own"], "own")
        _need(record["own"]["months"] > 0 and record["own"]["last_month"] // 100 <= record["years"]["sample_end"], "own")
        _need(record["passed"] == (record["comparison"]["verdict"] in ACCEPTED), "passed")
    if record["kind"] == SEALED:
        for name, window in record["windows"].items():
            _check_window(window, f"windows.{name}")
        _check_blocks(record["blocks"])
        _need([check["name"] for check in record["lookahead"]] == ["lint", "truncation", "poison", "frozen"], "lookahead")


def to_bytes(record: dict) -> bytes:
    """The one way to write a record: the same content always gives the same bytes."""
    validate(record)
    return (json.dumps(record, indent=1, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def _once(pairs):
    if len({name for name, _ in pairs}) != len(pairs):
        raise RecordError("a field is given twice")
    return dict(pairs)


def from_bytes(data: bytes, practice: bool = False) -> dict:
    """A record that fits the format, in the standard form. A practice record is refused unless it is asked for."""
    data = data.replace(b"\r\n", b"\n")
    try:
        record = json.loads(data.decode("ascii"), object_pairs_hook=_once)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RecordError("not a record") from None
    validate(record)
    if (record["schema"] == PRACTICE_SCHEMA) != practice:
        raise RecordError("a practice record" if not practice else "not a practice record")
    if to_bytes(record) != data:
        raise RecordError("not in the standard form")
    return record
