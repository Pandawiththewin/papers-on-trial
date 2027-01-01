"""FINDING 1 (false refusal): an honest, strictly per-stock signal is refused
when the panel's first (or last) month holds a single stock.

`pot.battery.separate._draw` needs both random halves to reach the panel's first
and last month. If exactly one stock occupies an endpoint month it can only land
in one half, so after 1000 draws `_draw` raises ValueError. In the battery this
surfaces as a FAIL; inside the vault (`pot.vault.run._check_separate` does NOT
wrap the `half_panels` generator in its try/except) it propagates and is reported
as `error`/`failed_after_paper_code` at stage `lookahead` -- an honest paper is
failed and one of its 12 runs is spent, with a misleading label. No value leaks.

Trigger is an unusual-but-legal data shape (a sparse endpoint month); dense CRSP
will not hit it, but a niche/sparse universe or an oddly bounded download can.

A fix must make "the panel cannot be halved" a SKIP / not-applicable outcome for
an otherwise honest per-stock signal (e.g. pad/patch endpoint coverage, or draw
halves that need only span the months each stock actually covers), NOT a refusal
or a `failed_after_paper_code` error. i.e. the first assertion below should stop
raising while the honest signal still passes on a normal panel.
"""

import re
from pathlib import Path

import pytest

import pot
from pot.battery.separate import check_separate
from pot.synth.world import make_world

WORKTREE = Path(pot.__file__).resolve().parents[1] == Path(__file__).resolve().parents[1]  # the engine beside this folder


def momentum(view):
    """Strictly each-stock-on-its-own: compounded own return, months t-11..t-1."""
    from pot.api import cumulative_return

    return cumulative_return(view, first_lag=11, last_lag=1)


def test_attacks_this_worktree():
    assert WORKTREE, f"pot resolved to the wrong tree: {pot.__file__}"


def test_honest_signal_passes_on_a_normal_panel():
    panel = make_world(seed=3, n_stocks=40, n_months=60, premium_sd=0.02)
    assert check_separate(momentum, panel, halves=3, seed=0).passed


def test_honest_signal_is_refused_when_one_stock_holds_the_first_month():
    panel = make_world(seed=3, n_stocks=40, n_months=60, premium_sd=0.02)
    first = panel["yyyymm"].min()
    keep = panel.loc[panel["yyyymm"] == first, "permno"].iloc[0]
    sparse = panel[~((panel["yyyymm"] == first) & (panel["permno"] != keep))].reset_index(drop=True)
    assert int((sparse["yyyymm"] == first).sum()) == 1

    # CURRENT behaviour: the honest per-stock signal is refused via a raised
    # ValueError about halving -- a fix should make this NOT raise.
    with pytest.raises(ValueError, match="cannot be halved"):
        check_separate(momentum, sparse, halves=3, seed=0)
