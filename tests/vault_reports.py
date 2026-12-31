"""Small valid reports for tests."""

import copy

IDENTITY = {
    "schema": "pot.report/1",
    "status": "released",
    "mode": "check",
    "paper_id": "toy_momentum",
    "run_id": "r-20270203-192210",
    "commit": "a" * 40,
    "wall_sha256": "b" * 64,
    "rules_version": "draft",
}
WINDOW = {
    "calendar_months": 3,
    "released_months": 2,
    "empty_months": 0,
    "thin_few_stocks": 1,
    "thin_concentrated": 0,
    "thin_overlap": 0,
    "mean": 0.0123,
    "t_plain": 2.1,
    "t_robust": 1.9,
}
EMPTY_WINDOW = {**{name: 0 for name in WINDOW}, "mean": None, "t_plain": None, "t_robust": None}


def check_report():
    windows = {"own": copy.deepcopy(WINDOW)}
    return {**IDENTITY, "windows": windows, "reproduces": True, "too_thin": True, "stocks_long": 95, "stocks_short": 100}


def sealed_report():
    windows = {"own": copy.deepcopy(WINDOW), "gap": dict(EMPTY_WINDOW), "post": dict(EMPTY_WINDOW)}
    series = [{"month": 196501, "ret": 0.0123}, {"month": 196503, "ret": -0.02}]
    return {**check_report(), "mode": "sealed", "windows": windows, "series": series}


def refused_report():
    return {**IDENTITY, "status": "refused", "refusal": "differencing"}


def error_report():
    error = {
        "stage": "signal",
        "child_exit": "error",
        "error_class": "KeyError",
        "file": "cases/toy_momentum/signal.py",
        "function": "compute_signal",
        "frames_in_repository": "1-5",
        "frames_elsewhere": "0",
    }
    return {**IDENTITY, "status": "error", "error": error}
