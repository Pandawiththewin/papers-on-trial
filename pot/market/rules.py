"""The settings for whole-market strategies, read from protocol/market_rules.yaml."""

from dataclasses import dataclass, fields
from pathlib import Path

import yaml

RULES_PATH = Path(__file__).resolve().parents[2] / "protocol" / "market_rules.yaml"


@dataclass(frozen=True)
class MarketRules:
    version: str
    min_position_changes: int
    position_change_tolerance: float
    edge_month_max_missing_weekdays: int
    comparison_tolerance: float
    n_cuts: int
    null_seeds: int
    null_bound_standard_errors: float
    null_daily_premium: float
    null_years_before_sample: int
    null_years_after_publication: int

    def __post_init__(self):
        for field in fields(self):
            # YAML reads 1e-12, without a point, as text.
            if type(getattr(self, field.name)) is not field.type:
                raise TypeError(f"{field.name} must be of type {field.type.__name__}")


def load_market_rules(path=RULES_PATH) -> MarketRules:
    return MarketRules(**yaml.safe_load(Path(path).read_text(encoding="utf-8")))
