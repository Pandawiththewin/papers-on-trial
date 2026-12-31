from pathlib import Path

import pytest
import yaml

from pot.trial.spec import SpecError, load_spec

TOY = Path("cases/toy_momentum/spec.yaml")


def write_variant(tmp_path, change) -> Path:
    raw = yaml.safe_load(TOY.read_text(encoding="utf-8"))
    change(raw)
    path = tmp_path / "spec.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return path


def test_toy_spec_loads():
    spec = load_spec(TOY)
    assert spec.paper_id == "toy_momentum"
    assert spec.sign == 1
    assert spec.n_quantiles == 3
    assert spec.weighting == "equal"
    assert spec.breakpoints == "all"
    assert (spec.sample_start_year, spec.sample_end_year, spec.publication_year) == (1965, 1975, 1976)
    assert len(spec.rules) == 2


def test_bad_sign_is_rejected(tmp_path):
    path = write_variant(tmp_path, lambda raw: raw["signal"].update(sign=2))
    with pytest.raises(SpecError, match="sign"):
        load_spec(path)


def test_missing_section_is_rejected(tmp_path):
    path = write_variant(tmp_path, lambda raw: raw.pop("portfolio"))
    with pytest.raises(SpecError, match="portfolio"):
        load_spec(path)


def test_rule_without_source_is_rejected(tmp_path):
    path = write_variant(tmp_path, lambda raw: raw["rules"][0].pop("source"))
    with pytest.raises(SpecError, match="source"):
        load_spec(path)


def test_sample_must_not_end_after_publication(tmp_path):
    path = write_variant(tmp_path, lambda raw: raw.update(publication_year=1970))
    with pytest.raises(SpecError, match="publication_year"):
        load_spec(path)


def test_unsupported_rebalance_is_rejected(tmp_path):
    path = write_variant(tmp_path, lambda raw: raw["portfolio"].update(rebalance="annual"))
    with pytest.raises(SpecError, match="rebalance"):
        load_spec(path)
