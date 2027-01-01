import dataclasses

import numpy as np
import pandas as pd
import pytest

from pot.data.months import month_range
from pot.stats.params import load_params
from pot.trial.sensitivity import SCALES, cost_sensitivity
from pot.trial.spec import load_spec

SPEC = load_spec("cases/toy_momentum/spec.yaml")  # own years 1965-1975, published 1976
PARAMS = load_params()
MONTHS = month_range(196501, 201212)
NOISE = np.where(np.arange(len(MONTHS)) % 2 == 0, 0.01, -0.01)


def series(mean):
    return pd.DataFrame({"yyyymm": MONTHS, "ret_ls": mean + NOISE})


def run(gross, cost):
    return cost_sensitivity(SPEC, series(gross), lambda scale: series(gross - scale * cost), PARAMS)


def test_a_cost_that_matters_changes_the_label():
    # Noise of 0.01 a month: 0.010 is far above luck in 132 own months. At double cost nothing is left.
    result = run(0.010, 0.005)
    assert result.labels == {0.5: "Still works", 1.0: "Still works", 2.0: "No profit after costs"}
    assert result.changes


def test_a_change_at_half_cost_counts_too():
    result = run(0.010, 0.010)
    assert result.labels == {0.5: "Still works", 1.0: "No profit after costs", 2.0: "No profit after costs"}
    assert result.changes


def test_a_small_cost_changes_nothing():
    result = run(0.010, 0.0001)
    assert set(result.labels.values()) == {"Still works"}
    assert not result.changes


def test_a_paper_that_never_worked_stays_so_at_any_cost():
    # The first gate looks at the return before costs, which no scale changes.
    result = run(0.0, 0.001)
    assert set(result.labels.values()) == {"Never worked"}
    assert not result.changes


def test_each_scale_is_asked_for_once():
    asked = []
    cost_sensitivity(SPEC, series(0.01), lambda scale: asked.append(scale) or series(0.01), PARAMS)
    assert asked == list(SCALES) == [0.5, 1.0, 2.0]


def test_the_result_cannot_be_changed():
    with pytest.raises(dataclasses.FrozenInstanceError):
        run(0.01, 0.0).changes = True
