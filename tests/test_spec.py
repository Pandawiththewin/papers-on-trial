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


# Company accounts

BOTH = {"annual": {"timing": "june", "items": ["at", "ceq"]}, "quarterly": {"items": ["ibq"]}}


def with_accounts(tmp_path, accounts):
    return load_spec(write_variant(tmp_path, lambda raw: raw.update(accounts=accounts)))


def test_a_case_without_the_section_declares_no_accounts():
    assert load_spec(TOY).accounts is None


def test_declared_accounts_are_loaded(tmp_path):
    accounts = with_accounts(tmp_path, BOTH).accounts
    assert (accounts.timing, accounts.annual, accounts.quarterly) == ("june", ("at", "ceq"), ("ibq",))


def test_either_part_may_be_absent(tmp_path):
    annual = with_accounts(tmp_path, {"annual": {"timing": "fixed_lag", "items": ["at"]}}).accounts
    assert (annual.timing, annual.annual, annual.quarterly) == ("fixed_lag", ("at",), ())
    quarterly = with_accounts(tmp_path, {"quarterly": {"items": ["ibq"]}}).accounts
    assert (quarterly.timing, quarterly.annual, quarterly.quarterly) == (None, (), ("ibq",))


@pytest.mark.parametrize(
    ("accounts", "message"),
    [
        (None, "annual or quarterly"),
        ({}, "annual or quarterly"),
        (["at"], "annual or quarterly"),
        ({**BOTH, "monthly": {"items": ["x"]}}, "unknown.*monthly"),
        ({"annual": {"timing": "june", "items": ["at"], "lag": 6}}, "unknown.*lag"),
        ({"quarterly": {"items": ["ibq"], "timing": "june"}}, "unknown.*timing"),
        ({"annual": {"items": ["at"]}}, "timing"),
        ({"annual": {"timing": "announcement", "items": ["at"]}}, "timing"),
        ({"annual": {"timing": "june"}}, "items"),
        ({"annual": {"timing": "june", "items": []}}, "at least one item"),
        ({"annual": None}, "annual"),
        ({"quarterly": {"items": []}}, "at least one item"),
        ({"quarterly": {"items": "ibq"}}, "at least one item"),
        ({"quarterly": {"items": ["IBQ"]}}, "lower-case"),
        ({"quarterly": {"items": ["ib q"]}}, "lower-case"),
        ({"quarterly": {"items": ["ibq\n"]}}, "lower-case"),
        ({"quarterly": {"items": [True]}}, "lower-case"),
        ({"quarterly": {"items": ["ibq", "ibq"]}}, "twice.*ibq"),
        ({"annual": {"timing": "june", "items": ["at"]}, "quarterly": {"items": ["at"]}}, "twice.*at"),
        ({"annual": {"timing": "june", "items": ["fyear"]}}, "not an accounting value.*fyear"),
        ({"quarterly": {"items": ["rdq"]}}, "not an accounting value.*rdq"),
    ],
)
def test_bad_accounts_are_refused(tmp_path, accounts, message):
    with pytest.raises(SpecError, match=message):
        with_accounts(tmp_path, accounts)
