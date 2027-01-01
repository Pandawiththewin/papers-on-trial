"""Small valid reports for tests."""

import copy

IDENTITY = {
    "schema": "pot.report/1",
    "status": "released",
    "mode": "check",
    "paper_id": "toy_momentum",
    "run_id": "r-20270203-210",
    "commit": "a" * 40,
    "wall_sha256": "b" * 64,
    "rules_version": "draft",
}
STATISTICS = {"mean": 0.0123, "t_plain": 2.1, "t_robust": 1.9}
CHECK_WINDOW = {"calendar_months": 132, "released_months": 120, "leading_months": 12, **STATISTICS}
SEALED_WINDOW = {"calendar_months": 3, "released_months": 2, **STATISTICS}
EMPTY_WINDOW = {"calendar_months": 0, "released_months": 0, "mean": None, "t_plain": None, "t_robust": None}

COSTS = {
    "blocks": [{"first_month": 196501, "months": 2, "cost": 0.0115}],
    "windows": {"own": {"turnover_long": 0.25, "turnover_short": 0.33, "spread_paid": 0.0099}, "gap": None, "post": None},
    "sources": {"quotes": 0.25, "estimated": 0.5, "filled": 0.2, "table": 0.05},
}


def check_report():
    windows = {"own": copy.deepcopy(CHECK_WINDOW)}
    return {**IDENTITY, "windows": windows, "reproduces": True, "too_thin": True, "stocks_long": "50-99", "stocks_short": "100-199"}


def sealed_report():
    windows = {"own": copy.deepcopy(SEALED_WINDOW), "gap": dict(EMPTY_WINDOW), "post": dict(EMPTY_WINDOW)}
    series = [{"month": 196501, "ret": 0.0123}, {"month": 196502, "ret": -0.02}]
    return {**check_report(), "mode": "sealed", "windows": windows, "series": series, "costs": copy.deepcopy(COSTS)}


def refused_report():
    return {**IDENTITY, "status": "refused", "refusal": "differencing"}


def error_report():
    """A failure before the paper's code ran."""
    error = {
        "stage": "load",
        "child_exit": "not_run",
        "error_class": "ContractError",
        "file": "pot/vault/inputs.py",
        "function": "load_crsp_monthly",
        "frames_in_repository": "1-5",
        "frames_elsewhere": "0",
    }
    return {**IDENTITY, "status": "error", "error": error}


def late_error_report():
    """A failure from the moment the paper's code first ran: the stage and one fixed word."""
    return {**IDENTITY, "status": "error", "error": {"stage": "signal", "error_class": "failed_after_paper_code"}}
