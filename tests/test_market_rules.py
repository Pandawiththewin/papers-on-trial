import dataclasses

import pytest
import yaml

from pot.market.rules import RULES_PATH, MarketRules, load_market_rules


def raw_rules():
    return yaml.safe_load(RULES_PATH.read_text(encoding="utf-8"))


def load_changed(tmp_path, raw):
    path = tmp_path / "rules.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return load_market_rules(path)


def test_rules_file_loads_with_the_agreed_values():
    assert load_market_rules() == MarketRules(
        version=raw_rules()["version"],  # "draft" until the freeze
        min_position_changes=20,
        position_change_tolerance=1e-9,
        edge_month_max_missing_weekdays=2,
        comparison_tolerance=1e-12,
        n_cuts=60,
        null_seeds=30,
        null_bound_standard_errors=3.0,
        null_daily_premium=0.0003,
        null_years_before_sample=5,
        null_years_after_publication=10,
    )


def test_rules_file_has_exactly_the_known_settings():
    assert set(raw_rules()) == {field.name for field in dataclasses.fields(MarketRules)}


def test_unknown_setting_is_rejected(tmp_path):
    with pytest.raises(TypeError, match="surprise"):
        load_changed(tmp_path, {**raw_rules(), "surprise": 1})


@pytest.mark.parametrize("name", sorted(field.name for field in dataclasses.fields(MarketRules)))
def test_missing_setting_is_rejected(tmp_path, name):
    raw = raw_rules()
    del raw[name]
    with pytest.raises(TypeError, match=name):
        load_changed(tmp_path, raw)


@pytest.mark.parametrize("name", ["min_position_changes", "comparison_tolerance"])
def test_text_where_a_number_belongs_is_rejected(tmp_path, name):
    with pytest.raises(TypeError, match=name):
        load_changed(tmp_path, {**raw_rules(), name: "1e-12"})
