# Built and tested on made-up data. Not part of version 1.
"""The trading-cost settings, read from protocol/cost_rules.yaml."""

from dataclasses import dataclass
from pathlib import Path

import yaml

RULES_PATH = Path(__file__).resolve().parents[2] / "protocol" / "cost_rules.yaml"
MEASURES = ("hl", "vov")
N_DECILES = 10


@dataclass(frozen=True)
class VolumeDivisor:
    last_month: int
    divisor: float


@dataclass(frozen=True)
class Exclusion:
    measure: str
    exchange: str
    last_month: int

    def __post_init__(self):
        if self.measure not in MEASURES:
            raise ValueError(f"exclusions: measure must be one of {MEASURES}")


@dataclass(frozen=True)
class Era:
    """Full spreads as decimals by size decile, largest stocks first. last_year None means no end."""

    first_year: int
    last_year: int | None
    spreads: tuple[float, ...]


@dataclass(frozen=True)
class CostRules:
    version: str
    quote_era_start: int
    max_spread: float
    min_valid_days: int
    winsor_quantile: float
    vov_constant: float
    trading_days_per_month: int
    deflator_base_month: int
    nasdaq_volume_divisors: tuple[VolumeDivisor, ...]
    exclusions: tuple[Exclusion, ...]
    fallback_table: tuple[Era, ...]


def _era(percent: list[float], **years) -> Era:
    if len(percent) != N_DECILES:
        raise ValueError("fallback_table: every era needs ten spreads, one per size decile")
    return Era(spreads=tuple(value / 100.0 for value in percent), **years)


LISTS = {"nasdaq_volume_divisors": VolumeDivisor, "exclusions": Exclusion, "fallback_table": _era}


def load_cost_rules(path=RULES_PATH) -> CostRules:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    for name, build in LISTS.items():
        if name in raw:
            raw[name] = tuple(build(**row) for row in raw[name])
    return CostRules(**raw)
