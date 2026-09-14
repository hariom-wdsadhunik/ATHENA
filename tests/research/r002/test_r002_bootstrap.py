"""Unit tests for ATHENA R002 Block Bootstrap Engine (D-R002-13)."""

import math

import numpy as np

from athena.research.r002.bootstrap import StationaryBlockBootstrap
from athena.research.r002.models import BootstrapStatus


def test_block_index_generation():
    """Verify stationary block index generator respects bounds and block structure."""
    rng = np.random.default_rng(42)
    indices = StationaryBlockBootstrap.generate_block_indices(n=100, mean_block_length=5.0, rng=rng)

    assert len(indices) == 100
    assert (indices >= 0).all() and (indices < 100).all()


def test_bca_confidence_interval_convergence():
    """Verify BCa bootstrap confidence interval convergence on clear positive contrast."""
    rng = np.random.default_rng(42)
    # 2D data: col 0 = Session 1, col 1 = Session 2
    # London systematic dominance
    l_vals = rng.normal(0.015, 0.003, size=150)
    a_vals = rng.normal(0.008, 0.002, size=150)
    data = np.column_stack([l_vals, a_vals])

    def mean_diff_fn(mat: np.ndarray) -> float:
        return float(np.mean(mat[:, 0] - mat[:, 1]))

    bca = StationaryBlockBootstrap.compute_bca_ci(
        data=data,
        statistic_fn=mean_diff_fn,
        iterations=500,
        random_seed=42,
    )

    assert bca.status == BootstrapStatus.VALID
    assert bca.lower is not None and bca.upper is not None
    assert bca.lower < bca.upper
    assert bca.lower > 0.0  # Entirely positive CI
    assert bca.acceleration_a is not None


def test_bca_degeneracy_fail_closed():
    """Verify that zero variance / degenerate jackknife marks BCa as DEGENERATE (D-R002-13)."""
    # Identical values across all daily blocks -> zero variance in jackknife
    data = np.full((100, 2), 0.0100)

    def dummy_fn(mat: np.ndarray) -> float:
        return float(np.mean(mat[:, 0] - mat[:, 1]))

    bca = StationaryBlockBootstrap.compute_bca_ci(
        data=data,
        statistic_fn=dummy_fn,
        iterations=100,
        random_seed=42,
    )

    assert bca.status == BootstrapStatus.DEGENERATE
    assert bca.lower is None
    assert bca.upper is None
    assert "degenerate" in bca.message.lower()


def test_percentile_auxiliary_diagnostic_isolation():
    """Verify percentile bootstrap is computed strictly as an auxiliary diagnostic."""
    rng = np.random.default_rng(42)
    data = rng.normal(0.01, 0.002, size=(100, 2))

    def stat_fn(mat: np.ndarray) -> float:
        return float(np.mean(mat[:, 0]))

    perc = StationaryBlockBootstrap.compute_percentile_ci(
        data=data,
        statistic_fn=stat_fn,
        iterations=200,
        random_seed=42,
    )

    assert perc.is_auxiliary_diagnostic is True
    assert math.isfinite(perc.lower)
    assert math.isfinite(perc.upper)
    assert perc.lower <= perc.upper
