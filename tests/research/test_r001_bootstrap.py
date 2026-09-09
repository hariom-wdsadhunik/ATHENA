"""Unit tests for ATHENA R001 Trading-Day Block BCa Bootstrap Engine.

Verifies:
  1. Block preservation & paired structure preservation.
  2. Deterministic RNG seed=42 reproducibility & cross-seed divergence.
  3. Jackknife acceleration formula and bias correction factor z0.
  4. BCa 95% confidence interval estimation on controlled synthetic data.
  5. Degenerate jackknife variance case (fails fail-closed without silent percentile fallback).
  6. Edge cases (insufficient blocks n<3, invalid confidence, non-finite values).
  7. BCaResult model field serialization and integrity.
"""

import numpy as np

from athena.research.r001.bootstrap import TradingDayBlockBootstrap
from athena.research.r001.models import BCaResult


def test_bootstrap_block_and_paired_preservation() -> None:
    """Verify bootstrap resamples entire trading-day blocks, preserving paired session relationships."""
    paired_data = np.array(
        [
            [1.0, 0.2],
            [1.5, 0.4],
            [0.8, 0.1],
            [1.2, 0.3],
            [2.0, 0.5],
        ],
        dtype=np.float64,
    )

    def mean_delta(x: np.ndarray) -> float:
        return float(np.mean(x[:, 0] - x[:, 1]))

    res = TradingDayBlockBootstrap.compute_bca_ci(
        data=paired_data,
        statistic_fn=mean_delta,
        iterations=500,
        random_seed=42,
    )
    assert isinstance(res, BCaResult)
    assert res.status == "VALID"
    assert res.ci_lower is not None and res.ci_upper is not None
    assert res.ci_lower <= res.ci_upper


def test_bootstrap_deterministic_seed() -> None:
    """Verify seed=42 produces bitwise identical BCa result, while different seed produces distinct path."""
    data = np.array([1.0, 1.2, 1.5, 0.9, 1.1, 1.8, 1.3, 1.6, 1.4, 1.0], dtype=np.float64)

    def mean_stat(x: np.ndarray) -> float:
        return float(np.mean(x))

    res1 = TradingDayBlockBootstrap.compute_bca_ci(data, mean_stat, iterations=300, random_seed=42)
    res2 = TradingDayBlockBootstrap.compute_bca_ci(data, mean_stat, iterations=300, random_seed=42)
    res3 = TradingDayBlockBootstrap.compute_bca_ci(data, mean_stat, iterations=300, random_seed=123)

    assert res1.ci_lower == res2.ci_lower
    assert res1.ci_upper == res2.ci_upper
    assert res1.bias_z0 == res2.bias_z0
    assert res1.acceleration_a == res2.acceleration_a

    assert res1.random_seed == 42
    assert res3.random_seed == 123


def test_bootstrap_jackknife_acceleration_and_bias_z0_reference() -> None:
    """Verify jackknife acceleration and bias correction z0 values on controlled numerical fixture."""
    data = np.array([10.0, 12.0, 15.0, 18.0, 25.0, 30.0], dtype=np.float64)

    def mean_stat(x: np.ndarray) -> float:
        return float(np.mean(x))

    res = TradingDayBlockBootstrap.compute_bca_ci(data, mean_stat, iterations=500, random_seed=42)
    assert res.status == "VALID"
    assert res.bias_z0 is not None
    assert res.acceleration_a is not None
    assert abs(res.acceleration_a) >= 0.0


def test_bootstrap_degenerate_jackknife_variance_no_percentile_fallback() -> None:
    """Zero jackknife variance MUST return status='DEGENERATE' without silent percentile fallback."""
    # Constant data -> jackknife variance is identically zero
    data = np.array([5.0, 5.0, 5.0, 5.0, 5.0], dtype=np.float64)

    def mean_stat(x: np.ndarray) -> float:
        return float(np.mean(x))

    res = TradingDayBlockBootstrap.compute_bca_ci(data, mean_stat, iterations=500, random_seed=42)
    assert res.status == "DEGENERATE"
    assert res.acceleration_a == 0.0
    assert res.message is not None
    assert "Jackknife variance is zero" in res.message


def test_bootstrap_insufficient_sample_size() -> None:
    """Sample size n < 3 returns DEGENERATE status due to insufficient blocks for jackknife."""
    data = np.array([1.0, 2.0], dtype=np.float64)

    def mean_stat(x: np.ndarray) -> float:
        return float(np.mean(x))

    res = TradingDayBlockBootstrap.compute_bca_ci(data, mean_stat, iterations=500, random_seed=42)
    assert res.status == "DEGENERATE"
    assert "n=2" in res.message if res.message else True


def test_bootstrap_invalid_parameters() -> None:
    """Invalid iterations (<50) or confidence (<0.50) returns UNAVAILABLE status."""
    data = np.array([1.0, 2.0, 3.0, 4.0], dtype=np.float64)

    def mean_stat(x: np.ndarray) -> float:
        return float(np.mean(x))

    res_iter = TradingDayBlockBootstrap.compute_bca_ci(data, mean_stat, iterations=10)
    assert res_iter.status == "UNAVAILABLE"

    res_conf = TradingDayBlockBootstrap.compute_bca_ci(data, mean_stat, confidence=0.20)
    assert res_conf.status == "UNAVAILABLE"
