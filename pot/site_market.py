"""What the site shows of the whole-market papers, worked out from the public records alone.

No monthly return of these papers is published, so none is read here: results/released/market/ holds averages, sums
over blocks of years and, once all papers were judged together, their p-values and the average over all of them.
"""

import math

from pot.market.record import WINDOWS, rounded
from pot.market.spec import MarketSpec
from pot.market.together import MarketRecords
from pot.stats.params import VerdictParams
from pot.stats.verdict import NEVER_WORKED, Verdict
from pot.vault.rules import ReleaseRules

# The words of pot/site_data.py hold here too, but for this one: a market paper has no outside check.
MARKET_REASONS = {
    (NEVER_WORKED, "not_reproduced"): "In the paper's own years, before costs, the average return is too close to zero to rule out luck.",
}
SERIES_NOTE = (
    "The monthly returns are not shown. In the months in which the strategy holds the market, its return is the source's own "
    "figure, and the project has no permission to pass that on. The sums over several years are shown instead."
)
# The names the site's contract gives to the checks a sealed run makes on the real data.
CHECKS = {"lint": "lint", "truncation": "real_data_truncation", "poison": "real_data_poison", "frozen": "real_data_later_years"}


def evidence_note(built_on: list[str]) -> str:
    """Whose returns a result rests on. Required on every card of a market paper."""
    return f"Built on: {'; '.join(built_on)}. This project did not compute those returns."


def signal_of(spec: MarketSpec) -> str:
    """The series and dates the rules look at, by the names in the rules file."""
    return ", ".join([*(need.name for need in spec.series), *spec.events])


def _window(window: dict, t_name: str, rules: ReleaseRules) -> dict:
    return {
        "first_year": window["first_month"] and window["first_month"] // 100,
        "last_year": window["last_month"] and window["last_month"] // 100,
        "months": window["months"],
        "gross": {"mean": rounded(window["mean"], rules.return_decimals), "t_stat": rounded(window[t_name], rules.t_decimals_sealed)},
        "net": None,
    }


def _retained(verdict: Verdict, post: dict, rules: ReleaseRules, params: VerdictParams) -> dict | None:
    if not math.isfinite(verdict.retention) or post["mean"] is None:
        return None
    shares = {"share": verdict.retention, "low": verdict.retention_low, "high": verdict.retention_high}
    return {**{name: rounded(value, rules.source_share_decimals) for name, value in shares.items()}, "level": params.retention_interval_level}


def market_fields(record: dict, verdict: Verdict, rules: ReleaseRules, params: VerdictParams) -> dict:
    """The fields of a card that come from the sealed record."""
    windows, post, found = record["windows"], record["windows"]["post"], record["comparison"]
    ratios = {"mean": found["mean_ratio"], "t_stat": found["t_ratio"]}
    return {
        "evidence": "public_series",
        "evidence_note": evidence_note(record["built_on"]),
        "paper_ratio": None if set(ratios.values()) == {None} else ratios,
        # The own years show the plain t-statistic, because the 1.96 rule uses it.
        "windows": {name: _window(windows[name], "t_plain" if name == "own" else "t_robust", rules) for name in WINDOWS},
        "retained": _retained(verdict, post, rules, params),
        "sharpe_post": None if post["t_plain"] is None else rounded(post["t_plain"] * math.sqrt(12 / post["months"]), rules.t_decimals_sealed),
        "series": None,
        "series_note": SERIES_NOTE,
        "blocks": record["blocks"],
        "costs": {
            "kind": "market",
            "position_changes": post["position_changes"],
            "break_even_one_way": rounded(post["break_even_one_way"], rules.return_decimals),
        },
        "checks": {
            "lookahead": [{"name": CHECKS[check["name"]], "result": check["result"]} for check in record["lookahead"]],
            "thin_months": None,
            "stocks_long": None,
            "stocks_short": None,
        },
    }


def market_pooled(records: MarketRecords, rules: ReleaseRules) -> dict | None:
    """The average over all tested papers, before costs. None until they were judged together."""
    pooled = records.joint and records.joint["pooled"]
    if not pooled:
        return None
    gross = {name: pooled[name] and {part: rounded(value, rules.return_decimals) for part, value in pooled[name].items()} for name in WINDOWS}
    return {"level": pooled["level"], "papers": pooled["papers"], "gross": gross}


def record_dates(records: MarketRecords) -> list[str]:
    """The days on which the final records were written."""
    final = [*records.sealed.values(), *records.not_tested.values(), *([records.joint] if records.joint else [])]
    return [record["ran"] for record in final]
