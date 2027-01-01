"""The release gate: from a strategy's monthly results to the report that may leave.

Every number in a report is computed here from the engine's output. The paper's
own code supplies only its signal; it never supplies a number that is released.
"""

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from pot.data.months import month_range
from pot.stats.params import VerdictParams
from pot.stats.se import series_stats
from pot.stats.windows import GAP, IN_SAMPLE, POST_PUB, window_labels
from pot.trial.spec import CaseSpec
from pot.vault.costs import Charged, costs_follow, release_costs
from pot.vault.differencing import CostRelease
from pot.vault.report import CHECK, RELEASED, SCHEMA, SEALED, STOCK_BANDS, validate
from pot.vault.rules import ReleaseRules

OK = "ok"
EMPTY = "empty"
FEW_STOCKS = "few_stocks"
CONCENTRATED = "concentrated"
OVERLAP = "overlap"
WINDOW_NAMES = {"own": IN_SAMPLE, "gap": GAP, "post": POST_PUB}
TINY = 1e-9  # forgives rounding noise in sums of weights, nothing more


class GateError(ValueError):
    """The engine's output is inconsistent. The message never holds a value."""


class InteriorGap(GateError):
    """A month is missing after the first one that could be released. Nothing is released then.

    A paper's code decides in which months it holds stocks. If single months could
    be missing, their pattern could spell out values.
    """


@dataclass(frozen=True)
class RunIdentity:
    paper_id: str
    run_id: str
    commit: str
    wall_sha256: str
    mode: str


@dataclass(frozen=True)
class GateResult:
    """report may leave the vault. cells is stock-level and stays in the ledger."""

    report: dict
    cells: pd.DataFrame  # yyyymm, permno, weight (long positive, short negative) for every month the report tells about
    precision: float  # how finely the released own-years mean is known
    own_months: int  # released months in the paper's own years
    costs: CostRelease | None  # what a sealed report tells about costs, by stock: for the ledger as well


def base_report(identity: RunIdentity, rules: ReleaseRules, status: str) -> dict:
    return {
        "schema": SCHEMA,
        "status": status,
        "mode": identity.mode,
        "paper_id": identity.paper_id,
        "run_id": identity.run_id,
        "commit": identity.commit,
        "wall_sha256": identity.wall_sha256,
        "rules_version": rules.version,
    }


def signed_cells(holdings: pd.DataFrame) -> pd.DataFrame:
    """Long minus short: one weight per month and stock. A stock held on both sides cancels out."""
    sign = np.where(holdings["side"] == "long", 1.0, -1.0)
    cells = holdings.assign(weight=holdings["weight"].to_numpy(dtype=float) * sign)
    return cells.groupby(["yyyymm", "permno"], as_index=False)["weight"].sum()


def _spread(weights: pd.Series, by) -> pd.DataFrame:
    """Per group: effective number of stocks and largest share, from the size of the weights."""
    size = weights.abs()
    total = size.groupby(by).sum()
    squares = (size**2).groupby(by).sum()
    largest = size.groupby(by).max()
    with np.errstate(divide="ignore", invalid="ignore"):
        # All weights zero means long and short are the same portfolio: nothing is left to release.
        effective = (total**2 / squares).fillna(0.0)
        share = (largest / total).fillna(1.0)
    return pd.DataFrame({"count": size.groupby(by).size(), "effective": effective, "share": share})


def month_reasons(holdings: pd.DataFrame, rules: ReleaseRules) -> pd.Series:
    """Per month: "ok", or the first release rule the month fails.

    The sides are checked one by one. Then the long-minus-short portfolio itself
    is checked, because that is what is released: two sides that hold the same
    stocks can each look well spread while their difference is mostly one stock.
    """
    weight = holdings["weight"].to_numpy(dtype=float)
    if not np.isfinite(weight).all() or (weight <= 0).any():
        raise GateError("holding weights must be positive and finite")
    if holdings.duplicated(["yyyymm", "side", "permno"]).any():
        raise GateError("a stock appears twice in one side of one month")
    by_side = _spread(holdings["weight"], [holdings["yyyymm"], holdings["side"]])
    sums = holdings.groupby(["yyyymm", "side"])["weight"].sum()
    if (sums - 1.0).abs().max() > 1e-6:
        raise GateError("the weights of a side do not add up to one")
    cells = signed_cells(holdings)
    net = _spread(cells["weight"], cells["yyyymm"])

    def spread_out(table):
        return (table["effective"] >= rules.min_effective - TINY) & (table["share"] <= rules.max_weight + TINY)

    enough = (by_side["count"] >= rules.min_stocks).unstack("side", fill_value=False)
    enough = enough.reindex(columns=["long", "short"], fill_value=False).all(axis=1)
    sides_ok = spread_out(by_side).unstack("side", fill_value=False)
    sides_ok = sides_ok.reindex(columns=["long", "short"], fill_value=False).all(axis=1)
    reasons = pd.Series(OK, index=net.index, dtype=object)
    reasons[~spread_out(net)] = OVERLAP
    reasons[~sides_ok] = CONCENTRATED
    reasons[~enough] = FEW_STOCKS
    return reasons


def _check_engine(monthly: pd.DataFrame, holdings: pd.DataFrame) -> None:
    """The engine's monthly table must describe the same portfolios as its holdings."""
    by_side = _spread(holdings["weight"], [holdings["yyyymm"], holdings["side"]])
    for side in ("long", "short"):
        rows = by_side.xs(side, level="side").reindex(monthly["yyyymm"])
        held = (monthly[f"n_{side}"] - monthly[f"n_{side}_missing"]).to_numpy(dtype=float)
        pairs = ((held, "count"), (monthly[f"n_eff_{side}"], "effective"), (monthly[f"max_weight_{side}"], "share"))
        for given, name in pairs:
            if not np.allclose(np.asarray(given, dtype=float), rows[name].to_numpy(dtype=float), rtol=1e-6, equal_nan=False):
                raise GateError("the monthly table and the holdings disagree")
    if monthly["yyyymm"].nunique() != len(monthly) or len(by_side) != 2 * len(monthly):
        raise GateError("the monthly table and the holdings cover different months")


def _calendar(spec: CaseSpec, name: str, data_end: int) -> list[int]:
    first_year, last_year = {
        "own": (spec.sample_start_year, spec.sample_end_year),
        "gap": (spec.sample_end_year + 1, spec.publication_year),
        "post": (spec.publication_year + 1, data_end // 100),
    }[name]
    if first_year > last_year:
        return []
    return [month for month in month_range(first_year * 100 + 1, last_year * 100 + 12) if month <= data_end]


def _months(spec: CaseSpec, mode: str, data_end: int, last_month: int) -> list[int]:
    """The months a release has to cover: from the start of the sample to the end of the data or of the own years."""
    names = ("own",) if mode == CHECK else tuple(WINDOW_NAMES)
    return [month for name in names for month in _calendar(spec, name, data_end) if month <= last_month]


def _first_released(passing, calendar: list[int], rules: ReleaseRules) -> list[int]:
    """The passing months of the calendar, or InteriorGap. Only months before the first of them may be missing.

    The end counts too: a series that could stop early would say something by where it stops.
    """
    released = [month for month in calendar if month in passing]
    if released:
        missing = len(calendar) - calendar.index(released[0]) - len(released)
        if missing > rules.max_interior_gap_months:
            raise InteriorGap("a month after the first released one is missing")
    return released


def month_log(spec: CaseSpec, holdings: pd.DataFrame, mode: str, rules: ReleaseRules, params: VerdictParams, last_month: int) -> str:
    """Which months fail and why, one per line. For the owner, inside the vault: this never leaves."""
    calendar = _months(spec, mode, params.data_end, last_month)
    reasons = month_reasons(holdings, rules).reindex(calendar, fill_value=EMPTY)
    lines = [f"{month} {reason}" for month, reason in reasons.items() if reason != OK]
    return "\n".join([*lines, f"released {int((reasons == OK).sum())} of {len(calendar)}"]) + "\n"


def _rounded(value: float, decimals: int) -> float | None:
    """A plain rounded number (never -0.0), or None when there is no number."""
    return round(float(value), decimals) + 0.0 if math.isfinite(value) else None


def window_statistics(values, mode: str, rules: ReleaseRules, params: VerdictParams) -> dict:
    """Mean and t-statistics of released (already rounded) returns; empty for a short window."""
    if len(values) < rules.min_months_for_statistics:
        return {"mean": None, "t_plain": None, "t_robust": None}
    stats = series_stats(values, params.newey_west_lags)
    decimals = rules.t_decimals_check if mode == CHECK else rules.t_decimals_sealed
    return {
        "mean": _rounded(stats.mean, rules.return_decimals),
        "t_plain": _rounded(stats.t_plain, decimals),
        "t_robust": _rounded(stats.t_robust, decimals),
    }


def _reproduces(values, rules: ReleaseRules, params: VerdictParams) -> bool | None:
    """Whether the own-years t-statistic reaches the verdict rules' gate. One yes or no, before costs."""
    if len(values) < rules.min_months_for_statistics:
        return None
    t = series_stats(values, params.newey_west_lags).t_plain
    return bool(math.isfinite(t) and round(t, params.gate_round_decimals) >= params.gate_t)


def _round_counts(released: int, calendar: int, multiple: int) -> dict:
    """Released and left-out months, each to the nearest multiple. A tie goes up for one and down for the
    other, so that the two together never tell more than one of them does."""
    left_out = calendar - released
    return {
        "released_months": multiple * ((2 * released + multiple) // (2 * multiple)),
        "leading_months": multiple * ((2 * left_out + multiple - 1) // (2 * multiple)),
    }


def _stock_band(monthly: pd.DataFrame, side: str) -> str | None:
    """The band that holds the average number of stocks with a return. The number itself stays in the vault."""
    if monthly.empty:
        return None
    average = float((monthly[f"n_{side}"] - monthly[f"n_{side}_missing"]).mean())
    return STOCK_BANDS[max(smallest for smallest in STOCK_BANDS if smallest <= average)]


def build_release(
    spec: CaseSpec,
    monthly: pd.DataFrame,
    holdings: pd.DataFrame,
    identity: RunIdentity,
    rules: ReleaseRules,
    params: VerdictParams,
    last_month: int,
    charged: Charged | None = None,
) -> GateResult:
    """Apply the monthly release rules and compute the report from the months that pass.

    last_month is the last month of the data the run was given. It must come from
    the data and not from the strategy's results, which the paper's code can shorten.
    charged holds the trading costs of the whole record. Sealed mode needs it, and check mode says nothing about costs.
    Raises InteriorGap when a month is missing after the first released one, and CostConcentrated when
    a few stocks make up most of the costs.
    The caller must still check the result against the earlier releases of all papers
    (pot.vault.differencing) before the report leaves.
    """
    if identity.mode not in (CHECK, SEALED) or identity.paper_id != spec.paper_id:
        raise GateError("the run does not match the case")
    if (charged is not None) != (identity.mode == SEALED):
        raise GateError("costs belong to a sealed run, and only there")
    if charged is not None and set(charged.result.monthly["yyyymm"]) != set(monthly["yyyymm"]):
        raise GateError("the costs and the returns cover different months")
    _check_engine(monthly, holdings)
    reasons = month_reasons(holdings, rules).reindex(monthly["yyyymm"]).to_numpy()
    calendar = _months(spec, identity.mode, params.data_end, last_month)
    wanted = _first_released(set(monthly["yyyymm"][reasons == OK]), calendar, rules)
    released = monthly[monthly["yyyymm"].isin(wanted)]
    released = released.assign(ret=released["ret_ls"].round(rules.return_decimals) + 0.0)

    def label(months):
        return window_labels(months, spec.sample_start_year, spec.sample_end_year, spec.publication_year, params.data_end)

    released_window = label(released["yyyymm"])
    names = ("own",) if identity.mode == CHECK else tuple(WINDOW_NAMES)
    windows = {}
    for name in names:
        values = released["ret"].to_numpy(dtype=float)[released_window == WINDOW_NAMES[name]]
        length = len(_calendar(spec, name, params.data_end))
        counts = {"released_months": len(values)}
        if identity.mode == CHECK:
            counts = _round_counts(len(values), length, rules.check_month_multiple)
        windows[name] = {
            "calendar_months": length,
            **counts,
            **window_statistics(values, identity.mode, rules, params),
        }

    own = released[released_window == IN_SAMPLE]
    own_values = own["ret"].to_numpy(dtype=float)
    lost = 1.0 - len(own_values) / windows["own"]["calendar_months"]
    report = {
        **base_report(identity, rules, RELEASED),
        "windows": windows,
        "reproduces": _reproduces(own_values, rules, params),
        "too_thin": bool(lost > rules.max_thin_share + TINY),
        "stocks_long": _stock_band(own, "long"),
        "stocks_short": _stock_band(own, "short"),
    }
    cost_release = None
    if identity.mode == SEALED:
        by_window = {name: [int(month) for month in released["yyyymm"][released_window == WINDOW_NAMES[name]]] for name in names}
        report["costs"], cost_release = release_costs(charged, by_window, rules)
        report["series"] = [{"month": int(month), "ret": float(ret)} for month, ret in zip(released["yyyymm"], released["ret"])]
    validate(report)
    cells = signed_cells(holdings[holdings["yyyymm"].isin(released["yyyymm"])]).reset_index(drop=True)
    precision = _precision(own_values, rules, params)
    return GateResult(report=report, cells=cells, precision=precision, own_months=len(own), costs=cost_release)


def _precision(values, rules: ReleaseRules, params: VerdictParams) -> float:
    """How finely the own-years mean is known from outside.

    The mean itself is rounded, but mean = t * standard error, so a t-statistic
    with many decimals could pin the mean down further. Take the finer of the two.
    """
    unit = 10.0**-rules.return_decimals
    if len(values) < rules.min_months_for_statistics:
        return unit
    se = series_stats(values, params.newey_west_lags).se_plain
    return min(unit, 10.0**-rules.t_decimals_check * se) if se > 0 else unit


def recheck(report: dict, spec: CaseSpec, rules: ReleaseRules, params: VerdictParams) -> None:
    """Outside the vault: recompute whatever a report allows to be recomputed.

    For a sealed report that is every statistic, because they are computed from
    the released months. For a check report it is only the calendar.
    """
    validate(report)
    if report["paper_id"] != spec.paper_id:
        raise GateError("the report belongs to another paper")
    if report["status"] != RELEASED:
        return
    for name, window in report["windows"].items():
        if window["calendar_months"] != len(_calendar(spec, name, params.data_end)):
            raise GateError("the report's calendar does not match the case")
    if report["mode"] != SEALED:
        return
    months = np.array([row["month"] for row in report["series"]], dtype=np.int64)
    returns = np.array([row["ret"] for row in report["series"]], dtype=float)
    labels = window_labels(months, spec.sample_start_year, spec.sample_end_year, spec.publication_year, params.data_end)
    calendar = _months(spec, SEALED, params.data_end, params.data_end)
    if not set(months) <= set(calendar):
        raise GateError("the series has months outside the paper's calendar")
    if len(months) and len(calendar[calendar.index(months[0]) : calendar.index(months[-1]) + 1]) - len(months) > rules.max_interior_gap_months:
        raise GateError("the series has a gap")
    for name, window in report["windows"].items():
        values = returns[labels == WINDOW_NAMES[name]]
        expected = {"released_months": len(values), **window_statistics(values, SEALED, rules, params)}
        if any(window[key] != value for key, value in expected.items()):
            raise GateError("the statistics do not follow from the released months")
    if not costs_follow(report, rules):
        raise GateError("the averages of the costs do not follow from their totals")
