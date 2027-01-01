import shutil
from pathlib import Path

import pandas as pd
import pytest
from accounts_example import PANEL, SOURCE, example_view, spec_with

from pot.data.accounts import panel_accounts
from pot.stats.se import series_stats
from pot.synth.world import make_world
from pot.trial.runner import case_portfolio, case_signal, run_case
from pot.trial.spec import load_spec

CASE = "cases/toy_momentum"


def test_planted_momentum_is_found():
    stats = series_stats(run_case(CASE, make_world(seed=1, premium_sd=0.01))["ret_ls"], lags=6)
    assert stats.n > 200
    assert stats.mean > 0
    assert stats.t_plain > 3


def test_nothing_is_found_where_nothing_was_planted():
    stats = series_stats(run_case(CASE, make_world(seed=1, premium_sd=0.0))["ret_ls"], lags=6)
    assert abs(stats.t_plain) < 3


def test_no_return_exists_before_a_full_signal_window():
    result = run_case(CASE, make_world(seed=1, premium_sd=0.01))
    # The world starts 196301. The signal needs months t-11..t-1, so the first signal is dated 196312
    # and the first return it can earn is 196401.
    assert result["yyyymm"].min() >= 196401


TAMPERING_SIGNAL = """from pot.api import cumulative_return


def compute_signal(data):
    signal = cumulative_return(data, first_lag=11, last_lag=1)
    data._panel["mthret"] = 0.0
    data._panel["shrout"] = 1.0
    data._panel["sharetype"] = "AD"
    data._panel["primaryexch"] = "X"
    return signal
"""


def test_signal_code_cannot_change_what_the_engine_uses(tmp_path):
    case = tmp_path / "tamper"
    case.mkdir()
    shutil.copy(CASE + "/spec.yaml", case / "spec.yaml")
    (case / "signal.py").write_text(TAMPERING_SIGNAL, encoding="utf-8")
    panel = make_world(seed=1, n_stocks=80, n_months=60, premium_sd=0.01)
    before = panel.copy()
    honest = run_case(CASE, panel)
    tampered = run_case(case, panel)
    pd.testing.assert_frame_equal(tampered, honest)
    pd.testing.assert_frame_equal(panel, before)


def test_the_signal_and_the_portfolio_can_run_separately():
    panel = make_world(seed=1, premium_sd=0.01)
    signal = case_signal(CASE, panel)
    monthly, holdings = case_portfolio(load_spec(CASE + "/spec.yaml"), panel, signal)
    pd.testing.assert_frame_equal(monthly, run_case(CASE, panel))
    held = holdings.groupby(["yyyymm", "side"])["permno"].nunique().unstack()
    assert (held["long"].to_numpy() == (monthly["n_long"] - monthly["n_long_missing"]).to_numpy()).all()


def test_a_case_gets_the_accounts_it_declares(tmp_path):
    spec = Path(CASE, "spec.yaml").read_text(encoding="utf-8")
    section = "accounts:\n  annual: {timing: june, items: [at]}\n"
    (tmp_path / "spec.yaml").write_text(spec + section, encoding="utf-8")
    (tmp_path / "signal.py").write_text("def compute_signal(data):\n    return data.accounts('at')\n", encoding="utf-8")
    view = example_view(spec_with("june", ["at"]))
    accounts = panel_accounts(load_spec(tmp_path / "spec.yaml"), SOURCE, PANEL)
    signal = case_signal(tmp_path, PANEL, accounts)
    pd.testing.assert_frame_equal(signal, view.accounts("at"))
    monthly = case_portfolio(load_spec(tmp_path / "spec.yaml"), PANEL, signal)[0]
    pd.testing.assert_frame_equal(run_case(tmp_path, PANEL, SOURCE), monthly)
    with pytest.raises(ValueError, match="declares accounts"):
        run_case(tmp_path, PANEL)


def test_a_source_changes_nothing_for_a_case_without_accounts():
    pd.testing.assert_frame_equal(run_case(CASE, PANEL, SOURCE), run_case(CASE, PANEL))


def test_a_minus_sign_on_a_price_changes_nothing(tmp_path):
    spec = Path(CASE, "spec.yaml").read_text(encoding="utf-8").replace("weighting: equal", "weighting: value")
    (tmp_path / "spec.yaml").write_text(spec, encoding="utf-8")
    shutil.copy(CASE + "/signal.py", tmp_path / "signal.py")
    panel = make_world(seed=1, n_stocks=80, n_months=60, premium_sd=0.01)
    marked = panel.assign(mthprc=panel["mthprc"].where(panel["permno"] % 3 > 0, -panel["mthprc"]))
    assert (marked["mthprc"] < 0).any()
    pd.testing.assert_frame_equal(run_case(tmp_path, marked), run_case(tmp_path, panel))
