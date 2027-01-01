"""FINDING 2 (hardening / defense-in-depth): the closed report schema accepts a
negative zero float, which survives the exact-bytes round trip as the distinct
token `-0.0`.

The schema (`pot.vault.report._number`) is the single gate on every number that
leaves the vault. It correctly rejects NaN, infinities, 1e308, denormals and any
out-of-range or over-precise value. It does NOT reject `-0.0`: `round(-0.0, 4) ==
-0.0` is true and `abs(-0.0) <= limit`, so `to_bytes` emits `-0.0` and `from_bytes`
accepts it. `-0.0` vs `0.0` is a one-bit channel (the sign) visible in the JSON.

This is NOT currently reachable: every released number is normalised with `+ 0.0`
in `pot.vault.release` (`_rounded`, and the series' `.round(4) + 0.0`), which turns
`-0.0` into `0.0`. So today the gate upstream closes the bit. The finding is that
the schema itself -- the thing the design calls "the only shape in which anything
leaves" and which `pot fetch` re-runs outside the vault -- does not enforce the
normalisation, so any future field or code path that reaches the schema without
`+ 0.0` would leak the sign bit unnoticed.

A fix must make `_number` reject negative zero (e.g. also require
`math.copysign(1.0, value) > 0 or value != 0.0`), so the schema matches the
gate's normalisation. i.e. the first assertion below should start raising.
"""

import re
from pathlib import Path

import pytest

import pot
from pot.vault.report import ReportError, from_bytes, to_bytes

WORKTREE = Path(pot.__file__).resolve().parents[1] == Path(__file__).resolve().parents[1]  # the engine beside this folder


def _check_report():
    return {
        "schema": "pot.report/1",
        "status": "released",
        "mode": "check",
        "paper_id": "toy_momentum",
        "run_id": "r-20270203-210",
        "commit": "a" * 40,
        "wall_sha256": "b" * 64,
        "rules_version": "draft",
        "windows": {"own": {"calendar_months": 132, "released_months": 120, "leading_months": 12,
                            "mean": 0.0123, "t_plain": 2.1, "t_robust": 1.9}},
        "reproduces": True,
        "too_thin": False,
        "stocks_long": "50-99",
        "stocks_short": "100-199",
    }


def test_attacks_this_worktree():
    assert WORKTREE, f"pot resolved to the wrong tree: {pot.__file__}"


def test_schema_accepts_negative_zero_in_a_released_number():
    report = _check_report()
    report["windows"]["own"]["mean"] = -0.0
    # CURRENT behaviour: accepted, and the sign survives as a distinct token.
    data = to_bytes(report)
    assert b'"mean": -0.0' in data
    assert from_bytes(data)["windows"]["own"]["mean"] == 0.0  # compares equal, but the bytes differ


def test_for_contrast_other_odd_floats_are_rejected():
    for bad in (float("nan"), float("inf"), 1e308, 5e-324, 10.0001):
        report = _check_report()
        report["windows"]["own"]["mean"] = bad
        with pytest.raises(ReportError):
            to_bytes(report)
