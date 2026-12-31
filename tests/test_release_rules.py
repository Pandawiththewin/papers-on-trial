import dataclasses

import pytest
import yaml

from pot.vault.rules import RULES_PATH, ReleaseRules, load_rules


def test_rules_file_holds_the_approved_thresholds():
    rules = load_rules()
    assert (rules.min_stocks, rules.min_effective, rules.max_weight) == (20, 10, 0.40)
    assert rules.return_decimals == 4
    assert rules.max_thin_share == 0.20
    assert (rules.max_interior_gap_months, rules.check_month_multiple) == (0, 12)
    assert (rules.max_check_releases, rules.max_runs_per_paper) == (6, 12)


def test_rules_file_has_exactly_the_known_settings():
    raw = yaml.safe_load(RULES_PATH.read_text(encoding="utf-8"))
    assert set(raw) == {field.name for field in dataclasses.fields(ReleaseRules)}


def test_unknown_setting_is_rejected(tmp_path):
    raw = yaml.safe_load(RULES_PATH.read_text(encoding="utf-8"))
    raw["surprise"] = 1
    path = tmp_path / "rules.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    with pytest.raises(TypeError):
        load_rules(path)
