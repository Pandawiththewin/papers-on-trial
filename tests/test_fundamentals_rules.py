import dataclasses

import pytest
import yaml

from pot.fundamentals.rules import RULES_PATH, FundamentalsRules, load_fundamentals_rules


def raw_rules():
    return yaml.safe_load(RULES_PATH.read_text(encoding="utf-8"))


def load_changed(tmp_path, raw):
    path = tmp_path / "rules.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return load_fundamentals_rules(path)


def test_rules_file_loads_with_the_agreed_values():
    assert load_fundamentals_rules() == FundamentalsRules(
        version="draft",
        link_tiers=(1, 2),
        accounts_window_months=28,
        fixed_lag_months=6,
        fixed_lag_max_age_months=17,
        announcement_lag_months=0,
        quarterly_fallback_lag_months=3,
        quarterly_max_age_months=8,
        restated_delay_months=12,
        validation_after_year=1975,
        validation_min_coverage=0.90,
        validation_min_agreement=0.97,
        validation_tolerance=0.0001,
    )


def test_unknown_setting_is_rejected(tmp_path):
    with pytest.raises(TypeError, match="surprise"):
        load_changed(tmp_path, raw_rules() | {"surprise": 1})


@pytest.mark.parametrize("name", [field.name for field in dataclasses.fields(FundamentalsRules)])
def test_missing_setting_is_rejected(tmp_path, name):
    raw = raw_rules()
    del raw[name]
    with pytest.raises(TypeError, match=name):
        load_changed(tmp_path, raw)


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("link_tiers", [2, 1]),
        ("link_tiers", []),
        ("link_tiers", 1),
        ("link_tiers", [1, 3]),
        ("fixed_lag_months", 0),  # usable in the month the period ends
        ("fixed_lag_months", 6.5),
        ("quarterly_fallback_lag_months", 0),
        ("announcement_lag_months", -1),
        ("announcement_lag_months", 0.5),
        ("announcement_lag_months", 9),  # past the greatest age
        ("fixed_lag_max_age_months", 5),  # too old before it is usable
        ("quarterly_max_age_months", 2),
        ("accounts_window_months", 27),  # the June rule uses a January year end for 28 months
        ("fixed_lag_max_age_months", 29),  # longer than the link looks back
        ("validation_min_coverage", 90),  # a percent, not a share
        ("validation_min_agreement", 0.0),
        ("validation_tolerance", -0.1),
        ("restated_delay_months", 0),
    ],
)
def test_settings_that_make_no_sense_are_rejected(tmp_path, name, value):
    with pytest.raises(ValueError, match=name):
        load_changed(tmp_path, raw_rules() | {name: value})
