"""The release thresholds, read from protocol/release_rules.yaml."""

from dataclasses import dataclass
from pathlib import Path

import yaml

RULES_PATH = Path(__file__).resolve().parents[2] / "protocol" / "release_rules.yaml"


@dataclass(frozen=True)
class ReleaseRules:
    version: str
    min_stocks: int
    min_effective: float
    max_weight: float
    return_decimals: int
    t_decimals_check: int
    t_decimals_sealed: int
    cost_decimals: int
    source_share_decimals: int
    min_months_for_statistics: int
    max_interior_gap_months: int
    check_month_multiple: int
    max_thin_share: float
    min_recovery_error: float
    max_combined_share: float
    combined_share_gain: float
    max_check_releases: int
    max_runs_per_paper: int
    lookahead_cuts: int
    separation_halves: int
    child_timeout_minutes: int


def load_rules(path=RULES_PATH) -> ReleaseRules:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return ReleaseRules(version=str(raw.pop("version")), **raw)
