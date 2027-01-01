from dataclasses import replace

import pytest
import yaml

from pot.trial.anchor import BANDS_PATH, compare_with_paper, load_bands
from pot.trial.targets import Claim, Targets

CLAIM = Claim("T1", "Mean.", "p. 1", 196301, 198912, 0.01, "monthly_return", 4.0, "exact", "")


def compare(mean, t, evidence="portfolio", signal_sign=1, **fields):
    claim = replace(CLAIM, **fields)
    return compare_with_paper(Targets("demo", "published", evidence, claim, (claim,)), mean, t, signal_sign)


@pytest.mark.parametrize(
    "mean, t, verdict",
    [
        (0.01, 4.0, "pass"),
        (0.0067, 4.0, "pass"),
        (0.015, 4.0, "pass"),
        (0.01, 2.68, "pass"),
        (0.01, 6.0, "pass"),
        (0.0066, 4.0, "marginal"),
        (0.0151, 4.0, "marginal"),
        (0.01, 2.6, "marginal"),
        (0.01, 6.1, "marginal"),
        (0.005, 8.0, "marginal"),
        (0.02, 2.0, "marginal"),
        (0.0049, 4.0, "fail"),
        (0.0201, 4.0, "fail"),
        (0.01, 1.9, "fail"),
        (0.01, 8.1, "fail"),
        (-0.01, -4.0, "fail"),
        (0.0, 0.0, "fail"),
    ],
)
def test_portfolio_evidence(mean, t, verdict):
    result = compare(mean, t)
    assert result.verdict == verdict
    assert result.mean_ratio == pytest.approx(mean / 0.01)
    assert result.t_ratio == pytest.approx(t / 4.0)


def test_a_negative_number_of_the_paper_needs_a_negative_rebuild():
    assert compare(-0.01, -4.0, value=-0.01, t_statistic=-4.0).verdict == "pass"
    result = compare(0.01, 4.0, value=-0.01, t_statistic=-4.0)
    assert result.verdict == "fail" and "sign" in result.reason


def test_an_annual_return_is_compared_a_twelfth_a_month():
    result = compare(0.01, 4.0, value=0.12, unit="annual_return")
    assert (result.verdict, result.mean_ratio) == ("pass", pytest.approx(1.0))
    assert compare(0.12, 4.0, value=0.12, unit="annual_return").verdict == "fail"
    assert compare(0.0067, 4.0, value=0.12, unit="annual_return").verdict == "pass"  # the edge, despite the division


@pytest.mark.parametrize("value, mean", [(0.0051, 0.003417), (0.0055, 0.00825)])
def test_a_rounding_error_does_not_decide_at_the_edge(value, mean):
    """0.67 and 1.50 times the value, which a computer's division puts just outside the band."""
    assert not 0.67 <= mean / value <= 1.50
    assert compare(mean, 4.0, value=value).verdict == "pass"


def test_without_a_t_statistic_the_mean_alone_decides_and_the_result_says_so():
    result = compare(0.008, 0.1, t_statistic=None)
    assert (result.verdict, result.t_ratio) == ("pass", None)
    assert "mean alone" in result.reason
    assert compare(0.006, 4.0, t_statistic=None).verdict == "marginal"
    assert "mean alone" not in compare(0.008, 4.0).reason


@pytest.mark.parametrize("evidence", ["portfolio", "regression", "event_study"])
def test_a_number_for_another_portfolio_is_not_comparable(evidence):
    result = compare(0.01, 4.0, evidence, matches_spec="different")
    assert (result.verdict, result.mean_ratio, result.t_ratio) == ("not_comparable", None, None)
    assert compare(0.01, 4.0, evidence, matches_spec="close").verdict == "pass"


@pytest.mark.parametrize("evidence", ["regression", "event_study"])
@pytest.mark.parametrize(
    "mean, t, verdict",
    [(0.0001, 1.96, "pass"), (0.5, 90.0, "pass"), (0.01, 1.95, "fail"), (-0.01, -4.0, "fail"), (0.0, 0.0, "fail")],
)
def test_other_evidence_needs_the_sign_and_a_clear_t_statistic(evidence, mean, t, verdict):
    assert compare(mean, t, evidence).verdict == verdict


def test_other_evidence_with_a_negative_number():
    assert compare(-0.01, -2.5, "event_study", value=-0.02, t_statistic=-3.0).verdict == "pass"
    assert compare(0.01, 2.5, "event_study", value=-0.02, t_statistic=-3.0).verdict == "fail"


def test_a_slope_is_read_with_the_direction_of_the_signal():
    """A paper's slope on a signal that predicts low returns is negative, and the strategy that sells it earns money."""
    slope = {"value": -1.4, "unit": "slope", "t_statistic": -3.0}
    assert compare(0.01, 3.0, "regression", signal_sign=-1, **slope).verdict == "pass"
    assert compare(0.01, 3.0, "regression", signal_sign=1, **slope).verdict == "fail"
    assert compare(0.01, 3.0, "regression", signal_sign=-1).verdict == "pass"  # a return is not turned round
    result = compare(0.01, 3.0, "regression", signal_sign=-1, **slope)
    assert (result.mean_ratio, result.t_ratio) == (None, pytest.approx(1.0))  # a slope is no return


def test_numbers_that_cannot_be_compared():
    assert compare(0.01, 4.0, unit="slope").verdict == "not_comparable"  # a slope, and the evidence is a portfolio
    for evidence in ("portfolio", "regression"):
        assert compare(0.01, 4.0, evidence, value=0.0).verdict == "not_comparable"
    assert compare(0.01, 4.0, t_statistic=0.0).verdict == "not_comparable"


@pytest.mark.parametrize("mean, t", [(float("nan"), 2.0), (0.01, float("nan")), (float("inf"), 2.0)])
def test_a_rebuild_without_numbers_is_an_error(mean, t):
    with pytest.raises(ValueError, match="finite"):
        compare(mean, t)


def test_the_bands_are_those_of_the_design():
    raw = yaml.safe_load(BANDS_PATH.read_text(encoding="utf-8"))
    assert raw["paper_number"] == {"pass_ratio": [0.67, 1.50], "marginal_ratio": [0.50, 2.00], "other_evidence_min_t": 1.96}
    assert raw["public_series"] == {
        "pass_correlation": 0.95, "pass_mean_ratio": [0.80, 1.25], "marginal_correlation": 0.85, "marginal_mean_ratio": [0.67, 1.50],
    }  # fmt: skip
    bands = load_bands()
    assert (bands.pass_ratio, bands.marginal_ratio, bands.other_evidence_min_t) == ((0.67, 1.5), (0.5, 2.0), 1.96)


@pytest.mark.parametrize(
    "section", [{"pass_ratio": [0.67, 1.5]}, {"pass_ratio": [1.5, 0.67], "marginal_ratio": [0.5, 2.0], "other_evidence_min_t": 1.96},
                {"pass_ratio": [0.4, 1.5], "marginal_ratio": [0.5, 2.0], "other_evidence_min_t": 1.96}]
)  # fmt: skip
def test_bad_bands_are_refused(tmp_path, section):
    path = tmp_path / "bands.yaml"
    path.write_text(yaml.safe_dump({"version": "draft", "paper_number": section}), encoding="utf-8")
    with pytest.raises((TypeError, ValueError)):
        load_bands(path)


def test_other_bands_give_another_answer():
    targets = Targets("demo", "published", "portfolio", CLAIM, (CLAIM,))
    strict = replace(load_bands(), pass_ratio=(0.99, 1.01))
    assert compare_with_paper(targets, 0.009, 4.0, 1, strict).verdict == "marginal"
