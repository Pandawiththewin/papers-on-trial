from pathlib import Path

import pytest
import yaml

from pot.fundamentals.contract import ANNUAL_COLUMNS, HISTORY_COLUMNS, QUARTERLY_COLUMNS
from pot.trial.check_case import load_case_spec
from pot.trial.spec import NOT_ITEMS, SpecError, load_spec

TOY = Path("cases/toy_momentum/spec.yaml")
NAMES_OF_COLUMNS = (
    "gvkey datadate fyear fyearq fqtr rdq cusip cik tic conm fyr consol popsrc datafmt indfmt curcd curcdq permno permco sic naics"
)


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
        ({"quarterly": {"items": ["ib_q"]}}, "lower-case"),
        ({"quarterly": {"items": ["1ibq"]}}, "lower-case"),
        ({"quarterly": {"items": ["ib\u00e9"]}}, "lower-case"),
        ({"quarterly": {"items": [""]}}, "lower-case"),
        ({"quarterly": {"items": ["ibq", "ibq"]}}, "twice.*ibq"),
        ({"annual": {"timing": "june", "items": ["at"]}, "quarterly": {"items": ["at"]}}, "twice.*at"),
        ({"annual": {"timing": "june", "items": ["fyear"]}}, "not an accounting value.*fyear"),
        ({"quarterly": {"items": ["rdq"]}}, "not an accounting value.*rdq"),
    ],
)
def test_bad_accounts_are_refused(tmp_path, accounts, message):
    with pytest.raises(SpecError, match=message):
        with_accounts(tmp_path, accounts)


@pytest.mark.parametrize("part", ["annual", "quarterly"])
@pytest.mark.parametrize("name", NAMES_OF_COLUMNS.split())
def test_a_column_that_names_or_describes_a_company_is_no_item(tmp_path, part, name):
    section = {"items": [name], **({"timing": "june"} if part == "annual" else {})}
    with pytest.raises(SpecError, match=f"not an accounting value.*accounts.{part}.*{name}"):
        with_accounts(tmp_path, {part: section})


def test_every_column_of_the_accounting_tables_that_is_no_value_is_listed():
    assert set(ANNUAL_COLUMNS) | set(QUARTERLY_COLUMNS) | set(HISTORY_COLUMNS) | set(NAMES_OF_COLUMNS.split()) <= NOT_ITEMS


def test_an_item_may_hold_digits(tmp_path):
    assert with_accounts(tmp_path, {"annual": {"timing": "june", "items": ["dd1", "revt"]}}).accounts.annual == ("dd1", "revt")


# Names the loader does not know


@pytest.mark.parametrize(
    "change, message",
    [
        (lambda raw: raw.update(acounts=BOTH), r"unknown settings in spec: \['acounts'\].*allowed.*'accounts'"),
        (lambda raw: raw.update(sign=1), r"unknown settings in spec: \['sign'\].*allowed"),
        (lambda raw: raw["sample"].update(start=1965), r"unknown settings in sample: \['start'\].*allowed.*'start_year', 'end_year'"),
        (lambda raw: raw["signal"].update(lag=1), r"unknown settings in signal: \['lag'\].*allowed.*'name', 'sign'"),
        (lambda raw: raw.update({1: "x"}), r"unknown settings in spec: \['1'\]"),
        (lambda raw: raw.update(sample="1965 to 1975"), "missing 'start_year' in sample"),
        (lambda raw: raw.update(signal="returns"), "missing 'name' in signal"),
    ],
)
def test_unknown_names_are_refused_everywhere(tmp_path, change, message):
    with pytest.raises(SpecError, match=message):
        load_spec(write_variant(tmp_path, change))


@pytest.mark.parametrize("case", sorted(path.parent.as_posix() for path in Path("cases").glob("*/spec.yaml")))
def test_every_spec_in_the_repository_loads(case):
    assert load_case_spec(case).paper_id == Path(case).name


# The universe and how portfolios are formed


def with_portfolio(tmp_path, **portfolio):
    return load_spec(write_variant(tmp_path, lambda raw: raw.update(portfolio=portfolio)))


def with_universe(tmp_path, universe):
    return load_spec(write_variant(tmp_path, lambda raw: raw.update(universe=universe)))


QUANTILES = {"n_quantiles": 5, "weighting": "value", "breakpoints": "nyse"}
SCORES = {"sort": "thresholds", "weighting": "equal", "long": {"at_least": 8}, "short": {"at_most": 1}}
EVERY_MONTH = tuple(range(1, 13))


def test_the_defaults_are_the_monthly_strategy_on_all_common_shares(tmp_path):
    for spec in (load_spec(TOY), with_portfolio(tmp_path, **QUANTILES)):
        assert (spec.universe, spec.exchanges) == ("ff_common", ("N", "A", "Q"))
        assert (spec.exclude_financials, spec.min_price) == (False, None)
        assert (spec.formation_months, spec.holding_months) == (EVERY_MONTH, 1)
        assert (spec.sort, spec.long_cut, spec.short_cut) == ("quantiles", None, None)


def test_universe_options_are_loaded(tmp_path):
    options = {"base": "ff_common", "exchanges": ["N", "A"], "exclude_financials": True, "min_price": 5}
    spec = with_universe(tmp_path, options)
    assert (spec.universe, spec.exchanges, spec.exclude_financials, spec.min_price) == ("ff_common", ("N", "A"), True, 5.0)
    spec = with_universe(tmp_path, {"base": "ff_common"})
    assert (spec.exchanges, spec.exclude_financials, spec.min_price) == (("N", "A", "Q"), False, None)


def test_formation_and_holding_months_are_loaded(tmp_path):
    spec = with_portfolio(tmp_path, **QUANTILES, formation_months=[12, 6], holding_months=12)
    assert (spec.formation_months, spec.holding_months) == ((6, 12), 12)
    spec = with_portfolio(tmp_path, **QUANTILES, formation_months="all", holding_months=60)
    assert (spec.formation_months, spec.holding_months) == (EVERY_MONTH, 60)


def test_a_holding_period_that_leaves_months_without_a_portfolio_is_refused(tmp_path):
    """The release gate refuses a record with gaps, so such a spec must fail when it is written, not at the sealed run."""
    for months, holding in (([6], 11), ([1, 4], 8), ([3, 6, 9, 12], 2)):
        with pytest.raises(SpecError, match="months without a portfolio"):
            with_portfolio(tmp_path, **QUANTILES, formation_months=months, holding_months=holding)
    for months, holding in (([6], 12), ([1, 4], 9), ([3, 6, 9, 12], 3), ("all", 1)):
        with_portfolio(tmp_path, **QUANTILES, formation_months=months, holding_months=holding)


def test_thresholds_are_loaded(tmp_path):
    spec = with_portfolio(tmp_path, **SCORES)
    assert (spec.sort, spec.long_cut, spec.short_cut) == ("thresholds", ("at_least", 8.0), ("at_most", 1.0))
    assert (spec.n_quantiles, spec.breakpoints) == (None, None)
    spec = with_portfolio(tmp_path, **{**SCORES, "long": {"at_most": -0.5}, "short": {"at_least": 0}})
    assert (spec.long_cut, spec.short_cut) == (("at_most", -0.5), ("at_least", 0.0))


@pytest.mark.parametrize(
    ("universe", "message"),
    [
        ("all_stocks", "universe must be one of"),
        (["ff_common"], "universe must be one of"),
        (None, "universe must be one of"),
        ({"exchanges": ["N"]}, "missing 'base'"),
        ({"base": "all_stocks"}, "universe base"),
        ({"base": "ff_common", "max_price": 5}, "unknown settings in universe.*max_price"),
        ({"base": "ff_common", "exchanges": []}, "exchanges"),
        ({"base": "ff_common", "exchanges": "N"}, "exchanges"),
        ({"base": "ff_common", "exchanges": ["N", "X"]}, "exchanges"),
        ({"base": "ff_common", "exchanges": ["N", "N"]}, "exchanges"),
        ({"base": "ff_common", "exclude_financials": "no"}, "exclude_financials"),
        ({"base": "ff_common", "exclude_financials": 1}, "exclude_financials"),
        ({"base": "ff_common", "min_price": 0}, "min_price"),
        ({"base": "ff_common", "min_price": -5}, "min_price"),
        ({"base": "ff_common", "min_price": "5"}, "min_price"),
        ({"base": "ff_common", "min_price": True}, "min_price"),
        ({"base": "ff_common", "min_price": None}, "min_price"),
        ({"base": "ff_common", "min_price": float("nan")}, "min_price"),
        ({"base": "ff_common", "min_price": float("inf")}, "min_price"),
    ],
)
def test_bad_universes_are_refused(tmp_path, universe, message):
    with pytest.raises(SpecError, match=message):
        with_universe(tmp_path, universe)


@pytest.mark.parametrize(
    ("portfolio", "message"),
    [
        ({**QUANTILES, "holding": 12}, "unknown settings in portfolio.*holding"),
        ({**QUANTILES, "formation_months": "june"}, "formation_months"),
        ({**QUANTILES, "formation_months": 6}, "formation_months"),
        ({**QUANTILES, "formation_months": []}, "formation_months"),
        ({**QUANTILES, "formation_months": [0]}, "formation_months"),
        ({**QUANTILES, "formation_months": [13]}, "formation_months"),
        ({**QUANTILES, "formation_months": [6, 6]}, "formation_months"),
        ({**QUANTILES, "formation_months": [6.0]}, "formation_months"),
        ({**QUANTILES, "formation_months": [True]}, "formation_months"),
        ({**QUANTILES, "holding_months": 0}, "holding_months"),
        ({**QUANTILES, "holding_months": 61}, "holding_months"),
        ({**QUANTILES, "holding_months": 1.5}, "holding_months"),
        ({**QUANTILES, "holding_months": True}, "holding_months"),
        ({**QUANTILES, "holding_months": "all"}, "holding_months"),
        ({**QUANTILES, "rebalance": "monthly", "holding_months": 6}, "rebalance"),
        ({**QUANTILES, "rebalance": "monthly", "formation_months": [6]}, "rebalance"),
        ({**QUANTILES, "sort": "deciles"}, "sort must be one of"),
        ({**QUANTILES, "long": {"at_least": 8}}, "unknown settings in portfolio.*long"),
        ({"weighting": "equal", "breakpoints": "all"}, "missing 'n_quantiles'"),
        ({**SCORES, "n_quantiles": 5}, "unknown settings in portfolio.*n_quantiles"),
        ({**SCORES, "breakpoints": "all"}, "unknown settings in portfolio.*breakpoints"),
        ({key: value for key, value in SCORES.items() if key != "short"}, "missing 'short'"),
        ({**SCORES, "long": 8}, "portfolio.long"),
        ({**SCORES, "long": {}}, "portfolio.long"),
        ({**SCORES, "long": {"above": 8}}, "portfolio.long"),
        ({**SCORES, "long": {"at_least": 8, "at_most": 9}}, "portfolio.long"),
        ({**SCORES, "long": {"at_least": "8"}}, "portfolio.long"),
        ({**SCORES, "short": {"at_most": True}}, "portfolio.short"),
        ({**SCORES, "short": {"at_most": float("nan")}}, "portfolio.short"),
        ({**SCORES, "short": {"at_most": 8}}, "overlap"),
        ({**SCORES, "short": {"at_most": 9}}, "overlap"),
        ({**SCORES, "short": {"at_least": 1}}, "overlap"),
        ({**SCORES, "long": {"at_most": 0}}, "overlap"),
        ({**SCORES, "long": {"at_most": 2}, "short": {"at_least": 2}}, "overlap"),
    ],
)
def test_bad_portfolios_are_refused(tmp_path, portfolio, message):
    with pytest.raises(SpecError, match=message):
        with_portfolio(tmp_path, **portfolio)


def test_thresholds_need_a_positive_sign(tmp_path):
    def change(raw):
        raw["signal"]["sign"] = -1
        raw["portfolio"] = SCORES

    with pytest.raises(SpecError, match="sign must be 1"):
        load_spec(write_variant(tmp_path, change))


def test_nyse_cut_points_need_nyse_stocks(tmp_path):
    def change(raw):
        raw["universe"] = {"base": "ff_common", "exchanges": ["A", "Q"]}
        raw["portfolio"] = QUANTILES

    with pytest.raises(SpecError, match="breakpoints nyse"):
        load_spec(write_variant(tmp_path, change))
