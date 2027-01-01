import json

import pytest
from vault_reports import check_report, error_report, late_error_report, refused_report, sealed_report

from pot.vault.report import MAX_BYTES, REFUSALS, ReportError, from_bytes, to_bytes, validate

ALL = [check_report, sealed_report, refused_report, error_report, late_error_report]


@pytest.mark.parametrize("make", ALL)
def test_a_valid_report_survives_writing_and_reading(make):
    data = to_bytes(make())
    assert from_bytes(data) == make()
    assert to_bytes(from_bytes(data)) == data


def change(report, path, value):
    *parents, last = path
    target = report
    for key in parents:
        target = target[key]
    target[last] = value
    return report


@pytest.mark.parametrize("make", ALL)
def test_an_extra_or_missing_field_is_refused(make):
    with pytest.raises(ReportError):
        validate({**make(), "note": "hello"})
    for name in make():
        report = make()
        del report[name]
        with pytest.raises(ReportError):
            validate(report)


@pytest.mark.parametrize(
    "path,value",
    [
        (["paper_id"], "Acme Corp"),
        (["paper_id"], "toy_momentum\n"),
        (["run_id"], "r-93436"),
        (["run_id"], "r-20270231-001"),
        (["run_id"], "r-20270203-192210"),  # a time of day: how long a run took could say something
        (["commit"], "A" * 40),
        (["rules_version"], "see notes"),
        (["mode"], "both"),
        (["status"], ["released"]),
        (["reproduces"], 1),
        (["stocks_long"], 97),  # a number, not a band
        (["stocks_long"], "97"),
        (["stocks_long"], "90-99"),
        (["stocks_long"], "0-19"),
        (["stocks_long"], 95.0),
        (["stocks_long"], True),
        (["windows", "own", "mean"], 0.01234),  # five decimals
        (["windows", "own", "mean"], float("nan")),
        (["windows", "own", "mean"], float("inf")),
        (["windows", "own", "mean"], "0.0123"),
        (["windows", "own", "mean"], 0),
        (["windows", "own", "t_plain"], 2.123),
        (["windows", "own", "t_plain"], 93436.0),
        (["windows", "own", "released_months"], -1),
        (["windows", "own", "released_months"], 121),  # not rounded to a multiple of twelve
        (["windows", "own", "leading_months"], 11),
        (["windows", "own", "released_months"], 144),  # more than the calendar has
        (["windows", "own", "thin_few_stocks"], 0),  # no count per reason, not even a zero
        (["windows", "own", "empty_months"], 0),
        (["windows", "own", "maximum"], 0.3),
        (["windows", "post"], {}),
    ],
)
def test_a_wrong_value_is_refused(path, value):
    with pytest.raises(ReportError):
        validate(change(check_report(), path, value))


@pytest.mark.parametrize(
    "series",
    [
        [{"month": 196503, "ret": 0.01}, {"month": 196501, "ret": 0.01}],
        [{"month": 196501, "ret": 0.01}, {"month": 196501, "ret": 0.01}],
        [{"month": 196513, "ret": 0.01}, {"month": 196601, "ret": 0.01}],
        [{"month": 196501, "ret": 0.01}],
        [{"month": 196501, "ret": 0.01, "n": 20}, {"month": 196502, "ret": 0.01}],
    ],
)
def test_a_wrong_series_is_refused(series):
    with pytest.raises(ReportError):
        validate({**sealed_report(), "series": series})


@pytest.mark.parametrize(
    "field,value",
    [
        ("error_class", "AcmeCorpError"),
        ("file", "cases/toy_momentum/signal.py:93436"),
        ("file", "C:/somewhere/signal.py"),
        ("function", "price is 12.5"),
        ("frames_elsewhere", "777"),
        ("stage", "row 12"),
        ("message", "x"),
    ],
)
def test_a_wrong_error_block_is_refused(field, value):
    with pytest.raises(ReportError):
        validate(change(error_report(), ["error", field], value))


def numbers_in(value, path=()):
    """The path to every decimal number in a report."""
    if isinstance(value, float):
        yield list(path)
    elif isinstance(value, (dict, list)):
        for key, item in value.items() if isinstance(value, dict) else enumerate(value):
            yield from numbers_in(item, (*path, key))


@pytest.mark.parametrize("make", [check_report, sealed_report])
def test_a_negative_zero_is_refused_wherever_a_number_is_allowed(make):
    """Before: the sign of a zero was one more yes-or-no answer, which the schema let through (red team, F2)."""
    paths = list(numbers_in(make()))
    assert len(paths) >= 3
    for path in paths:
        with pytest.raises(ReportError):
            to_bytes(change(make(), path, -0.0))
    counts = to_bytes(make()).replace(b'"calendar_months": ', b'"calendar_months": -')
    for altered in (to_bytes(make()).replace(b"0.0123", b"-0.0"), counts):
        with pytest.raises(ReportError):
            from_bytes(altered)


def test_a_sealed_report_has_no_count_of_lost_months():
    for name in ("leading_months", "empty_months", "thin_few_stocks", "thin_concentrated", "thin_overlap"):
        with pytest.raises(ReportError):
            validate(change(sealed_report(), ["windows", "own", name], 0))
    with pytest.raises(ReportError):
        validate(change(sealed_report(), ["windows", "own", "released_months"], 1))  # the series has two


@pytest.mark.parametrize("stage", ["signal", "lookahead", "portfolio", "gate"])
def test_a_failure_after_the_papers_code_ran_says_only_the_stage(stage):
    validate(change(late_error_report(), ["error", "stage"], stage))
    # None of the detail that is allowed before the paper's code runs.
    with pytest.raises(ReportError):
        validate(change(error_report(), ["error", "stage"], stage))
    for name, value in {**error_report()["error"], "child_exit": "timeout", "error_class": "KeyError"}.items():
        if name != "stage":
            with pytest.raises(ReportError):
                validate(change(change(late_error_report(), ["error", "stage"], stage), ["error", name], value))


def test_halves_that_could_not_be_drawn_have_their_own_word():
    for stage in ("signal", "lookahead", "portfolio", "gate"):
        report = change(change(late_error_report(), ["error", "error_class"], "CannotBeHalved"), ["error", "stage"], stage)
        if stage == "lookahead":
            validate(report)
            continue
        with pytest.raises(ReportError):
            validate(report)


def test_the_short_form_is_only_for_failures_after_the_papers_code_ran():
    for stage in ("prepare", "load"):
        with pytest.raises(ReportError):
            validate(change(late_error_report(), ["error", "stage"], stage))


def test_an_early_error_names_only_files_of_the_engine():
    with pytest.raises(ReportError):
        validate(change(error_report(), ["error", "file"], "cases/toy_momentum/signal.py"))


def test_a_refusal_is_one_listed_word_and_nothing_else():
    for reason in REFUSALS:
        validate(change(refused_report(), ["refusal"], reason))
    for reason in ("93436", "differencing 93436", 7, None, ["differencing"]):
        with pytest.raises(ReportError):
            validate(change(refused_report(), ["refusal"], reason))
    for name in ("count", "month", "stage", "error"):
        with pytest.raises(ReportError):
            validate({**refused_report(), name: 1})


def test_refusals_never_repeat_the_value_or_the_unknown_name():
    for report in (change(check_report(), ["paper_id"], "SECRETVALUE"), {**check_report(), "SECRETVALUE": 1}):
        with pytest.raises(ReportError) as caught:
            validate(report)
        assert "SECRETVALUE" not in str(caught.value)


def test_only_the_standard_form_is_read():
    data = to_bytes(check_report())
    text = data.decode()
    for altered in (
        json.dumps(check_report()).encode(),  # same content, other spacing
        data + b" ",
        text.replace('"too_thin": true', '"too_thin": true, "too_thin": true').encode(),
        text.replace("0.0123", "NaN").encode(),
        text.replace("0.0123", "0.01230").encode(),
        b"\xff" + data,
        b"[" * 100_000,
        b"x" * (MAX_BYTES + 1),
    ):
        with pytest.raises(ReportError):
            from_bytes(altered)
