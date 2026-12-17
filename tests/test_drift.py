"""Drift math: no drift when distributions match, clear drift when they move."""

import numpy as np
import pandas as pd

from pipelines.drift import FEATURES, population_stability_index


def test_psi_zero_for_same_distribution():
    rng = np.random.default_rng(0)
    s = pd.Series(rng.normal(size=5000))
    assert population_stability_index(s, s) < 0.01


def test_psi_flags_a_shift():
    rng = np.random.default_rng(1)
    ref = pd.Series(rng.normal(0, 1, 5000))
    cur = pd.Series(rng.normal(3, 1, 5000))
    assert population_stability_index(ref, cur) > 0.2


def test_feature_list_is_six():
    assert len(FEATURES) == 6
    assert "contract_code" in FEATURES
