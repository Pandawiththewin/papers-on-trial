"""The frozen verdict parameters, read from protocol/verdict_rules.yaml."""

from dataclasses import dataclass
from pathlib import Path

import yaml

RULES_PATH = Path(__file__).resolve().parents[2] / "protocol" / "verdict_rules.yaml"


@dataclass(frozen=True)
class VerdictParams:
    version: str
    data_end: int
    gate_t: float
    gate_round_decimals: int
    fdr_q: float
    min_post_pub_months: int
    newey_west_lags: int
    retention_interval_level: float
    leaning_threshold: float
    negative_note_t: float
    bootstrap_draws: int
    bootstrap_mean_block_months: int
    bootstrap_seed: int
    bootstrap_min_resampled_months: int
    bootstrap_familywise_level: float


def load_params(path=RULES_PATH) -> VerdictParams:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    bootstrap = raw.pop("bootstrap")
    return VerdictParams(
        version=str(raw.pop("version")),
        **raw,
        **{f"bootstrap_{name}": value for name, value in bootstrap.items()},
    )
