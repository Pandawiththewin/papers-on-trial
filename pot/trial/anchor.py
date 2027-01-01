"""Compare a rebuild with the number the paper reports for its own years (design spec, section 7, step 5)."""

import math
from dataclasses import dataclass
from pathlib import Path

import yaml

from pot.trial.targets import Targets

BANDS_PATH = Path(__file__).resolve().parents[2] / "protocol" / "replication_bands.yaml"
PASS, MARGINAL, FAIL, NOT_COMPARABLE = "pass", "marginal", "fail", "not_comparable"
MONTHS = {"monthly_return": 1, "annual_return": 12}  # a slope is not a return, so it has no entry
RATIO_DECIMALS = 9  # so that a division's rounding error does not decide at the edge of a band


@dataclass(frozen=True)
class Bands:
    pass_ratio: tuple[float, float]  # lowest and highest
    marginal_ratio: tuple[float, float]
    other_evidence_min_t: float

    def __post_init__(self):
        (low, high), (lowest, highest) = self.pass_ratio, self.marginal_ratio
        if not 0 < lowest <= low < high <= highest:
            raise ValueError("the pass band must lie inside the marginal band, each with its lower end first")


@dataclass(frozen=True)
class Comparison:
    verdict: str  # pass, marginal, fail or not_comparable
    mean_ratio: float | None  # rebuild divided by paper; None where the two cannot be divided
    t_ratio: float | None
    reason: str


def load_bands(path=BANDS_PATH) -> Bands:
    section = yaml.safe_load(Path(path).read_text(encoding="utf-8"))["paper_number"]
    return Bands(**{name: tuple(value) if isinstance(value, list) else value for name, value in section.items()})


def _inside(ratios: list[float], band: tuple[float, float]) -> bool:
    return all(band[0] <= round(ratio, RATIO_DECIMALS) <= band[1] for ratio in ratios)


def _judge_portfolio(mean_ratio: float, t_ratio: float | None, bands: Bands) -> tuple[str, str]:
    ratios = [mean_ratio] if t_ratio is None else [mean_ratio, t_ratio]
    what = "the mean alone, because the paper gives no t-statistic" if t_ratio is None else "the mean and the t-statistic"
    if min(ratios) < 0:
        return FAIL, f"judged on {what}: the sign differs from the paper's"
    for verdict, band in ((PASS, bands.pass_ratio), (MARGINAL, bands.marginal_ratio)):
        if _inside(ratios, band):
            return verdict, f"judged on {what}: within {band[0]:.2f} to {band[1]:.2f} of the paper's"
    low, high = bands.marginal_ratio
    return FAIL, f"judged on {what}: outside {low:.2f} to {high:.2f} of the paper's"


def _judge_other(same_sign: bool, t_statistic: float, bands: Bands) -> tuple[str, str]:
    """For a regression or an event study, whose numbers are on another scale than a portfolio's return."""
    if not same_sign:
        return FAIL, "the sign differs from the paper's"
    if abs(t_statistic) < bands.other_evidence_min_t:
        return FAIL, f"the sign agrees, but the t-statistic is below {bands.other_evidence_min_t}"
    return PASS, f"the sign agrees and the t-statistic is at least {bands.other_evidence_min_t}"


def compare_with_paper(
    targets: Targets, mean_monthly: float, t_statistic: float, signal_sign: int, bands: Bands | None = None
) -> Comparison:
    """Judge a rebuild's mean monthly return and t-statistic, for the paper's own years, by the primary claim.

    signal_sign: the sign in the case's spec. It is used for a slope only. A
    paper reports the slope on the signal itself, so where a high signal
    predicts a low return the slope is negative and the strategy's return positive.
    """
    if not (math.isfinite(mean_monthly) and math.isfinite(t_statistic)):
        raise ValueError("the mean and the t-statistic of the rebuild must be finite numbers")
    bands = load_bands() if bands is None else bands
    claim, portfolio = targets.primary, targets.evidence == "portfolio"
    if claim.matches_spec == "different":
        return Comparison(NOT_COMPARABLE, None, None, "the paper's number is for another portfolio than the spec's")
    if claim.value == 0 or claim.t_statistic == 0:
        return Comparison(NOT_COMPARABLE, None, None, "the paper's number is zero")
    months = MONTHS.get(claim.unit)
    if portfolio and months is None:
        return Comparison(NOT_COMPARABLE, None, None, "the paper's number is a slope, not a return of the portfolio")
    direction = signal_sign if months is None else 1
    mean_ratio = None if months is None else mean_monthly / (claim.value / months)
    t_ratio = None if claim.t_statistic is None else direction * t_statistic / claim.t_statistic
    if portfolio:
        verdict, reason = _judge_portfolio(mean_ratio, t_ratio, bands)
    else:
        verdict, reason = _judge_other(direction * mean_monthly * claim.value > 0, t_statistic, bands)
    return Comparison(verdict, mean_ratio, t_ratio, reason)
