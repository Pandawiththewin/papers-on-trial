import dataclasses

import pytest
import yaml

from pot.stats.params import RULES_PATH, VerdictParams, load_params


def test_rules_file_loads_with_the_agreed_values():
    params = load_params()
    assert params.data_end == 202512
    assert params.gate_t == 1.96
    assert params.fdr_q == 0.05
    assert params.min_post_pub_months == 120
    assert params.newey_west_lags == 6
    assert params.bootstrap_draws == 10000
    assert params.bootstrap_mean_block_months == 12


def test_rules_file_has_exactly_the_known_settings():
    raw = yaml.safe_load(RULES_PATH.read_text(encoding="utf-8"))
    names = {key for key in raw if key != "bootstrap"} | {f"bootstrap_{key}" for key in raw["bootstrap"]}
    assert names == {field.name for field in dataclasses.fields(VerdictParams)}


def test_unknown_setting_is_rejected(tmp_path):
    raw = yaml.safe_load(RULES_PATH.read_text(encoding="utf-8"))
    raw["surprise"] = 1
    path = tmp_path / "rules.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    with pytest.raises(TypeError):
        load_params(path)
