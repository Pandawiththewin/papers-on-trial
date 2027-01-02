# Built and tested on made-up data. Not part of version 1.
"""The settings for accounting data, read from protocol/fundamentals_rules.yaml."""

from dataclasses import dataclass, fields
from pathlib import Path

import yaml

RULES_PATH = Path(__file__).resolve().parents[2] / "protocol" / "fundamentals_rules.yaml"
JUNE_RULE_MAX_AGE = 28  # a year ending in January of y-1 is used until May of y+1
TIER_ORDERS = ((1,), (1, 2))


@dataclass(frozen=True)
class FundamentalsRules:
    version: str
    link_tiers: tuple[int, ...]
    accounts_window_months: int
    fixed_lag_months: int
    fixed_lag_max_age_months: int
    announcement_lag_months: int
    quarterly_fallback_lag_months: int
    quarterly_max_age_months: int
    restated_delay_months: int
    validation_after_year: int
    validation_min_coverage: float
    validation_min_agreement: float
    validation_tolerance: float

    def __post_init__(self):
        if self.link_tiers not in TIER_ORDERS:
            raise ValueError("link_tiers must be [1] or [1, 2]")
        for field in fields(self):
            value = getattr(self, field.name)
            least = 0 if field.name == "announcement_lag_months" else 1
            if field.type is int and (type(value) is not int or value < least):
                raise ValueError(f"{field.name} must be a whole number of at least {least}")
        for name in ("validation_min_coverage", "validation_min_agreement"):
            if not 0 < getattr(self, name) <= 1:
                raise ValueError(f"{name} must be a share above 0 and at most 1")
        if not self.validation_tolerance >= 0:
            raise ValueError("validation_tolerance must not be negative")
        if self.fixed_lag_max_age_months < self.fixed_lag_months:
            raise ValueError("fixed_lag_max_age_months must be at least fixed_lag_months")
        if self.quarterly_max_age_months < self.quarterly_fallback_lag_months:
            raise ValueError("quarterly_max_age_months must be at least quarterly_fallback_lag_months")
        if self.quarterly_max_age_months < self.announcement_lag_months:
            raise ValueError("quarterly_max_age_months must be at least announcement_lag_months")
        longest = max(JUNE_RULE_MAX_AGE, self.fixed_lag_max_age_months, self.quarterly_max_age_months)
        if self.accounts_window_months < longest:
            raise ValueError(
                "accounts_window_months must be at least 28 (the June rule), fixed_lag_max_age_months and quarterly_max_age_months"
            )


def load_fundamentals_rules(path=RULES_PATH) -> FundamentalsRules:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if isinstance(raw.get("link_tiers"), list):
        raw["link_tiers"] = tuple(raw["link_tiers"])
    return FundamentalsRules(**raw)
