import dataclasses

import pytest
import yaml

from pot.costs.rules import RULES_PATH, CostRules, load_cost_rules


def raw_rules():
    return yaml.safe_load(RULES_PATH.read_text(encoding="utf-8"))


def load_changed(tmp_path, raw):
    path = tmp_path / "rules.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return load_cost_rules(path)


def test_rules_file_loads_with_the_agreed_values():
    rules = load_cost_rules()
    assert rules.version == "draft"
    assert rules.quote_era_start == 200105
    assert rules.max_spread == 0.5
    assert rules.min_valid_days == 12
    assert rules.winsor_quantile == 0.999
    assert rules.vov_constant == 8.0
    assert rules.trading_days_per_month == 21
    assert rules.deflator_base_month == 200001
    assert [(row.last_month, row.divisor) for row in rules.nasdaq_volume_divisors] == [
        (200101, 2.0), (200112, 1.8), (200312, 1.6),
    ]
    assert {(row.measure, row.exchange, row.last_month) for row in rules.exclusions} == {
        ("vov", "Q", 198212), ("hl", "Q", 199212), ("vov", "A", 196112), ("hl", "A", 196112),
    }


def test_table_is_converted_from_percent_to_decimals():
    eras = {era.first_year: era for era in load_cost_rules().fallback_table}
    assert sorted(eras) == [1926, 1946, 1963, 1983, 1993, 2003, 2017]
    assert eras[1926].spreads[0] == pytest.approx(0.0084)
    assert eras[1993].spreads[9] == pytest.approx(0.0724)
    assert eras[2003].spreads[9] == pytest.approx(0.0302)
    assert eras[2017].spreads[0] == pytest.approx(0.0008)
    assert eras[2003].last_year == 2016
    assert eras[2017].last_year is None


def test_rules_file_has_exactly_the_known_settings():
    assert set(raw_rules()) == {field.name for field in dataclasses.fields(CostRules)}


def test_unknown_setting_is_rejected(tmp_path):
    raw = raw_rules()
    raw["surprise"] = 1
    with pytest.raises(TypeError, match="surprise"):
        load_changed(tmp_path, raw)


@pytest.mark.parametrize("name", sorted(raw_rules()))
def test_missing_setting_is_rejected(tmp_path, name):
    raw = raw_rules()
    del raw[name]
    with pytest.raises(TypeError, match=name):
        load_changed(tmp_path, raw)


@pytest.mark.parametrize("name", ["nasdaq_volume_divisors", "exclusions", "fallback_table"])
def test_unknown_and_missing_settings_inside_a_list_are_rejected(tmp_path, name):
    raw = raw_rules()
    raw[name][0]["surprise"] = 1
    with pytest.raises(TypeError, match="surprise"):
        load_changed(tmp_path, raw)
    raw = raw_rules()
    raw[name][0].popitem()
    with pytest.raises(TypeError, match="missing"):
        load_changed(tmp_path, raw)


def test_every_era_needs_ten_deciles(tmp_path):
    raw = raw_rules()
    raw["fallback_table"][2]["percent"].pop()
    with pytest.raises(ValueError, match="ten"):
        load_changed(tmp_path, raw)


def test_unknown_measure_in_an_exclusion_is_rejected(tmp_path):
    raw = raw_rules()
    raw["exclusions"][0]["measure"] = "vvo"
    with pytest.raises(ValueError, match="measure"):
        load_changed(tmp_path, raw)
