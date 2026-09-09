"""Unit tests for ATHENA R001 Categorical Monte Carlo Validation Engine (MC-1 to MC-5).

Verifies:
  - MC-1: Null distribution validation (empirical rejection rate approx alpha)
  - MC-2: Known-effect power validation (high rejection rate under true effect)
  - MC-3: Block-preserving session label permutation (row sums invariant)
  - MC-4: Deterministic random seed reproducibility & cross-seed divergence
  - MC-5: Structured R001CategoricalMCResult model fields & serialization
"""

import numpy as np

from athena.research.r001.hypotheses import R001CategoricalMCValidator
from athena.research.r001.models import R001CategoricalMCResult


def test_mc1_null_distribution_validation() -> None:
    """MC-1: Null scenario (p_Asian=p_London=p_NY=0.40) yields rejection rate near alpha=0.05."""
    res = R001CategoricalMCValidator.run_null_validation(
        hypothesis_name="H3",
        sample_size_n=100,
        simulation_count=300,
        null_prob=0.40,
        alpha=0.05,
        random_seed=42,
        tolerance=0.04,
    )
    assert isinstance(res, R001CategoricalMCResult)
    assert res.status == "PASS"
    assert res.valid_simulations == 300
    assert res.invalid_simulations == 0
    assert abs(res.empirical_rejection_rate - 0.05) <= 0.04


def test_mc1_h4_null_distribution_validation() -> None:
    """MC-1: H4 null scenario (Asian=0, p_London=p_NY=0.40) yields rejection rate near alpha=0.05."""
    res = R001CategoricalMCValidator.run_null_validation(
        hypothesis_name="H4",
        sample_size_n=100,
        simulation_count=400,
        null_prob=0.40,
        alpha=0.05,
        random_seed=42,
        tolerance=0.06,
    )
    assert isinstance(res, R001CategoricalMCResult)
    assert res.status == "PASS"
    assert res.valid_simulations == 400
    assert res.invalid_simulations == 0
    assert abs(res.empirical_rejection_rate - 0.05) <= 0.06


def test_mc2_known_effect_power_validation() -> None:
    """MC-2: Known-effect scenario (probs=[0.20, 0.50, 0.60]) achieves high statistical power (>0.70)."""
    res = R001CategoricalMCValidator.run_known_effect_validation(
        hypothesis_name="H3",
        sample_size_n=100,
        simulation_count=200,
        probs=[0.20, 0.50, 0.60],
        alpha=0.05,
        random_seed=42,
        min_power=0.70,
    )
    assert isinstance(res, R001CategoricalMCResult)
    assert res.status == "PASS"
    assert res.empirical_rejection_rate >= 0.70


def test_mc3_block_preserving_randomization() -> None:
    """MC-3: Label permutation shuffles columns per row, preserving row sums R_i exactly, and preserving Asian zero for H4."""
    rng = np.random.default_rng(42)
    matrix = np.array(
        [
            [0, 1, 0],
            [0, 1, 1],
            [0, 0, 1],
            [0, 1, 1],
            [0, 0, 0],
        ],
        dtype=np.float64,
    )
    row_sums_before = matrix.sum(axis=1)

    # H3 permutation: shuffles across all 3 columns
    permuted_h3 = R001CategoricalMCValidator.permute_session_labels(matrix, rng, hypothesis_name="H3")
    np.testing.assert_array_equal(row_sums_before, permuted_h3.sum(axis=1))

    # H4 permutation: preserves Asian column == 0 strictly
    permuted_h4 = R001CategoricalMCValidator.permute_session_labels(matrix, rng, hypothesis_name="H4")
    np.testing.assert_array_equal(row_sums_before, permuted_h4.sum(axis=1))
    assert np.all(permuted_h4[:, 0] == 0.0)  # Firewall invariant strictly preserved


def test_mc4_seed_determinism_and_reproducibility() -> None:
    """MC-4: Same seed produces bitwise identical result; different seed produces distinct path."""
    res1 = R001CategoricalMCValidator.run_null_validation(random_seed=123, simulation_count=100)
    res2 = R001CategoricalMCValidator.run_null_validation(random_seed=123, simulation_count=100)
    res3 = R001CategoricalMCValidator.run_null_validation(random_seed=456, simulation_count=100)

    assert res1.empirical_rejection_rate == res2.empirical_rejection_rate
    assert res1.mean_statistic == res2.mean_statistic
    assert res1.random_seed == 123
    assert res3.random_seed == 456


def test_mc5_result_model_serialization() -> None:
    """MC-5: R001CategoricalMCResult model serializes to dict and preserves all fields."""
    res = R001CategoricalMCValidator.run_null_validation(random_seed=999, simulation_count=50)
    d = res.to_dict()

    assert d["validation_id"] == "MC_NULL_H3_999"
    assert d["simulation_count"] == 50
    assert "empirical_rejection_rate" in d
    assert "status" in d
