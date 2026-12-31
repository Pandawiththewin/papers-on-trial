import pandas as pd
import pytest
from test_fundamentals_contract import annual, history, quarterly

from pot.data.contract import ContractError
from pot.fundamentals.filters import standard_annual, standard_history, standard_quarterly

OTHER = {"consol": "P", "popsrc": "I", "datafmt": "SUMM_STD", "indfmt": "FS"}


@pytest.mark.parametrize(
    ("keep", "table", "currency"), [(standard_annual, annual, "curcd"), (standard_quarterly, quarterly, "curcdq")]
)
def test_each_flag_removes_its_second_row(keep, table, currency):
    for column, value in {**OTHER, currency: "CAD"}.items():
        both = pd.concat([table(), table().assign(**{column: value})])
        pd.testing.assert_frame_equal(keep(both), table())


@pytest.mark.parametrize(("keep", "table"), [(standard_annual, annual), (standard_quarterly, quarterly), (standard_history, history)])
def test_exact_copies_are_removed(keep, table):
    pd.testing.assert_frame_equal(keep(pd.concat([table(), table()])), table())


def test_two_different_standard_rows_for_one_period_are_refused_and_counted():
    twice = pd.concat([annual(), annual().assign(at=9.5)])
    with pytest.raises(ContractError, match="2 rows repeat") as info:
        standard_annual(twice)
    assert "987654" not in str(info.value)
    with pytest.raises(ContractError, match="2 rows repeat"):
        standard_quarterly(pd.concat([quarterly(), quarterly().assign(atq=9.5)]))


def test_one_quarter_under_two_fiscal_labels_is_kept_for_the_timing_step():
    # A changed fiscal year relabels a quarter. Choosing here, by a later row, would be a look-ahead.
    relabelled = quarterly().iloc[[1]].assign(fyearq=1970, fqtr=5)
    assert len(standard_quarterly(pd.concat([quarterly(), relabelled]))) == 3


def test_history_records_that_end_before_they_start_are_dropped():
    empty = history().iloc[[0]].assign(secinfoenddt=pd.Timestamp("1970-01-14"))
    pd.testing.assert_frame_equal(standard_history(pd.concat([history(), empty])), history())
