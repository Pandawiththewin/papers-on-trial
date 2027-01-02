"""The format of the public records: what fits, and what must never get in."""

import json

import pytest

from pot.market.record import FALLBACK_RULE, PRACTICE_SCHEMA, RecordError, from_bytes, max_check_runs, to_bytes

HASH = "a" * 64
WINDOW = {"first_month": 197701, "last_month": 202512, "months": 588, "mean": 0.004, "se_robust": 0.001, "t_plain": 4.1, "t_robust": 4.0}
TRADING = {"periods": 588, "position_changes": 40, "turnover": 0.1, "break_even_one_way": 0.01}
NONE = {**dict.fromkeys(WINDOW), "months": 0, **dict.fromkeys(TRADING), "periods": 0, "position_changes": 0}
OWN = {**WINDOW, "first_month": 196501, "last_month": 197512, "months": 132}
RUN = {
    "schema": "pot.market/1", "protocol_version": "v1.0", "commit": "b" * 40, "ran": "2027-01-09", "paper_id": "made1976",
    "frozen": {"spec.yaml": HASH, "signal.py": HASH, "targets.yaml": HASH},
    "years": {"sample_start": 1965, "sample_end": 1975, "publication": 1976},
    "sources": [{"source": "french_monthly", "file": "x.zip", "sha256": HASH, "size": 10, "downloaded": "2027-01-01T10:00:00Z"}],
    "built_on": ["Ken French's market factor"],
    "comparison": {"verdict": "pass", "mean_ratio": 1.1, "t_ratio": 0.9, "reason": "judged on the mean"},
}  # fmt: skip
LOOKAHEAD = [{"name": name, "result": "pass"} for name in ("lint", "truncation", "poison", "frozen")]


def check() -> dict:
    return {**json.loads(json.dumps(RUN)), "kind": "check", "number": 1, "passed": True, "own": dict(OWN), "lookahead": LOOKAHEAD[:3]}


def sealed() -> dict:
    blocks = [{"first_year": year, "last_year": year + 4, "months": 60, "sum": 0.1} for year in range(1965, 2020, 5)]
    blocks.append({"first_year": 2020, "last_year": 2025, "months": 72, "sum": -0.1})
    windows = {"own": {**OWN, **TRADING}, "gap": dict(NONE), "post": {**WINDOW, **TRADING}}
    return {**json.loads(json.dumps(RUN)), "kind": "sealed", "windows": windows, "blocks": blocks, "series_sha256": HASH, "lookahead": list(LOOKAHEAD)}


def test_good_records_are_read_back_as_they_were():
    for record in (check(), sealed()):
        assert from_bytes(to_bytes(record)) == record
        assert from_bytes(to_bytes(record).replace(b"\n", b"\r\n")) == record  # git may change the line ends


def put(record, path, value):
    *way, last = path
    for name in way:
        record = record[name]
    record[last] = value


@pytest.mark.parametrize(
    "path, value",
    [
        (("returns",), [0.01, 0.02]),
        (("windows", "own", "returns"), [0.01]),
        (("windows", "own", "mean"), [0.01, 0.02]),
        (("windows", "own", "mean"), float("nan")),
        (("windows", "own", "mean"), 0.1234567891),
        (("windows", "own", "months"), 131),
        (("blocks",), [{"first_year": 2025, "last_year": 2025, "months": 12, "sum": 0.1}]),
        (("blocks", 0, "last_year"), 1968),
        (("blocks", 0, "months"), 12),
        (("blocks", 1, "first_year"), 1969),
        (("blocks", 0, "sum"), 0.12345),
        (("lookahead",), LOOKAHEAD[:3]),
        (("lookahead", 1), {"name": "truncation", "result": "FAIL"}),
        (("years", "sample_start"), "1965"),
        (("sources",), []),
        (("sources", 0, "downloaded"), "yesterday"),
        (("built_on",), []),
        (("frozen",), {"spec.yaml": HASH}),
        (("schema",), "pot.report/1"),
        (("protocol_version",), "1"),
        (("kind",), "other"),
        (("comparison", "verdict"), "great"),
    ],
)
def test_what_a_sealed_record_may_not_hold(path, value):
    record = sealed()
    put(record, path, value)
    with pytest.raises(RecordError):
        to_bytes(record)


@pytest.mark.parametrize(
    "path, value",
    [(("number",), 4), (("number",), 0), (("passed",), False), (("own", "last_month"), 197601), (("windows",), {}), (("own", "months"), 0)],
)
def test_what_a_check_record_may_not_hold(path, value):
    record = check()
    put(record, path, value)
    with pytest.raises(RecordError):
        to_bytes(record)


def test_a_practice_record_is_never_taken_for_a_real_one():
    data = to_bytes({**sealed(), "schema": PRACTICE_SCHEMA})
    with pytest.raises(RecordError, match="practice"):
        from_bytes(data)
    assert from_bytes(data, practice=True)["schema"] == PRACTICE_SCHEMA
    with pytest.raises(RecordError, match="practice"):
        from_bytes(to_bytes(sealed()), practice=True)


def test_only_the_standard_form_is_read():
    data = to_bytes(check())
    with pytest.raises(RecordError, match="standard form"):
        from_bytes(data + b"\n")
    with pytest.raises(RecordError, match="twice"):
        from_bytes(data.replace(b' "number": 1,', b' "number": 2,\n "number": 1,'))
    with pytest.raises(RecordError, match="not a record"):
        from_bytes(b"{")


def test_the_number_of_check_runs_comes_from_the_fallback_rule(tmp_path):
    rule = tmp_path / "rule.yaml"
    text = FALLBACK_RULE.read_text(encoding="utf-8")
    rule.write_text(text.replace("max_check_runs: 3", "max_check_runs: 2"), encoding="utf-8")
    assert (max_check_runs(), max_check_runs(rule)) == (3, 2)
    for wrong in ("0", "'3'", "true"):
        rule.write_text(f"max_check_runs: {wrong}\n", encoding="utf-8")
        with pytest.raises(ValueError, match="whole number"):
            max_check_runs(rule)
