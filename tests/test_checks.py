import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import reproduce_check
import stats_checks


def test_reported_numbers_reproduce_from_committed_files():
    failed = [name for name, ok, _ in reproduce_check.run_checks() if not ok]
    assert failed == []


def test_holm_is_monotone_and_bounded():
    adj = stats_checks.holm_adjust([0.01, 0.04, 0.03])
    assert adj[0] == 0.03 and all(0 <= p <= 1 for p in adj)


def test_morans_i_detects_clustering():
    rng = np.random.default_rng(0)
    lon, lat = rng.uniform(0, 1, 400), rng.uniform(0, 1, 400)
    nb = stats_checks.knn_weights(lon, lat, 8)
    smooth = lon + lat
    noise = rng.normal(size=400)
    assert stats_checks.morans_i(smooth, nb) > 0.8
    assert abs(stats_checks.morans_i(noise, nb)) < 0.15


def test_cohens_d_zero_for_identical_samples():
    a = np.arange(10.0)
    assert stats_checks.cohens_d(a, a) == 0.0
