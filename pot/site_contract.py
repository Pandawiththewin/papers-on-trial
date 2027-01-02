"""The fields the site's files may hold, and the check that an output holds exactly those.

site/DATA.md says what each field means, and site/lib/contract.ts checks the values
when the site is built. This list is the exporter's own: a field that is not in it
cannot be written.
"""

from pot.stats.verdict import LABELS
from pot.vault.report import COST_WINDOWS

WINDOWS = COST_WINDOWS  # own, gap, post
# A field maps to None when it holds a plain value or a list of plain values, to a dict when it
# holds an object, and to a list of one dict when it holds a list of objects. Any field may be null.
HEADER = dict.fromkeys(("schema", "fake", "provisional", "uses_wrds", "protocol_version", "data_through"))
STAT = dict.fromkeys(("mean", "t_stat"))
INTERVAL = dict.fromkeys(("mean", "low", "high"))
LINKS = dict.fromkeys(("spec", "code", "review"))
SCALED = dict.fromkeys(("outcome", "changes"))
ROW = {
    **dict.fromkeys(("id", "title", "authors", "year", "kind", "category", "outcome", "tags", "evidence", "replication")),
    "mean": dict.fromkeys(WINDOWS),
    "retained": None,
    "sharpe_post": None,
}
POOLED_MARKET = {"level": None, "papers": dict.fromkeys(WINDOWS), "gross": dict.fromkeys(WINDOWS, INTERVAL)}
UNFINISHED_ROW = dict.fromkeys(("id", "title", "authors", "year", "journal", "kind", "state"))
SCOREBOARD = {
    **HEADER,
    "as_of": None,
    "totals": {
        "planned": None,
        "finished": None,
        "outcomes": dict.fromkeys(LABELS),
        "pooled": {
            "level": None,
            "papers": dict.fromkeys(WINDOWS),
            "gross": dict.fromkeys(WINDOWS, INTERVAL),
            "net": dict.fromkeys(WINDOWS, INTERVAL),
        },
        "pooled_market": POOLED_MARKET,
    },
    "papers": [ROW],
    "unfinished": [UNFINISHED_ROW],
}
UNFINISHED = {**HEADER, **UNFINISHED_ROW, "links": LINKS, "not_tested_reason": None}
CARD = {
    **HEADER,
    **dict.fromkeys(("state", "id", "title", "authors", "year", "journal", "kind", "category", "signal")),
    "rules": [dict.fromkeys(("id", "text", "source", "basis"))],
    "ambiguities": [dict.fromkeys(("question", "choice"))],
    "links": LINKS,
    **dict.fromkeys(("outcome", "tags", "reason", "negative_since_publication")),
    **dict.fromkeys(("evidence", "evidence_note", "replication", "replication_note")),
    "paper_ratio": STAT,
    "windows": dict.fromkeys(WINDOWS, {**dict.fromkeys(("first_year", "last_year", "months")), "gross": STAT, "net": STAT}),
    "retained": dict.fromkeys(("share", "low", "high", "level")),
    "sharpe_post": None,
    "series": {"first_month": None, "gross": None, "cost_blocks": [dict.fromkeys(("months", "cost"))]},
    "series_note": None,
    "blocks": [dict.fromkeys(("first_year", "last_year", "months", "sum"))],
    "costs": {
        "kind": None,
        "shares": dict.fromkeys(("closing_quotes", "estimated", "similar_stock", "rule_of_thumb")),
        "windows": dict.fromkeys(WINDOWS, dict.fromkeys(("turnover_long", "turnover_short", "spread_paid"))),
        "half": SCALED,
        "double": SCALED,
    },
    "checks": {"lookahead": [dict.fromkeys(("name", "result"))], **dict.fromkeys(("thin_months", "stocks_long", "stocks_short"))},
}

# A whole-market strategy has no researched cost, so its card says something else about costs.
MARKET_CARD = {**CARD, "costs": dict.fromkeys(("kind", "position_changes", "break_even_one_way"))}


class ContractError(ValueError):
    """The output holds a field the contract does not name, or lacks one it does."""


def _is_plain(value) -> bool:
    return not isinstance(value, dict) and not (isinstance(value, list) and any(isinstance(item, (dict, list)) for item in value))


def check_fields(value, shape, where: str) -> None:
    """Raise ContractError unless value has exactly the fields of shape, at every depth."""
    if value is None:
        return
    if shape is None:
        if not _is_plain(value):
            raise ContractError(f"{where} must be a plain value")
    elif isinstance(shape, list):
        if not isinstance(value, list):
            raise ContractError(f"{where} must be a list")
        for place, item in enumerate(value):
            check_fields(item, shape[0], f"{where}[{place}]")
    else:
        if not isinstance(value, dict):
            raise ContractError(f"{where} must be an object")
        for name in sorted(set(value) ^ set(shape)):
            raise ContractError(f"{where}.{name} is not in the contract" if name in value else f"{where}.{name} is missing")
        for name, part in shape.items():
            check_fields(value[name], part, f"{where}.{name}")
