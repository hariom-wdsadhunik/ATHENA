"""Unit tests for ATHENA R002 Statistical Machinery (D-R002-02, D-R002-03, D-R002-05, D-R002-06, D-R002-12)."""

import math

import numpy as np
import pytest

from athena.research.r002.models import AlternativeType, ContrastType, TestStatus
from athena.research.r002.stats import (
    calculate_nsr,
    holm_bonferroni_adjustment,
    paired_wilcoxon_signed_rank,
)


def test_calculate_nsr():
    """Verify NSR formulation and input validation."""
    assert calculate_nsr(105.0, 95.0, 100.0) == 0.10
    assert calculate_nsr(100.0, 100.0, 100.0) == 0.0

    with pytest.raises(ValueError, match="Open price must be strictly positive"):
        calculate_nsr(100.0, 90.0, 0.0)
    with pytest.raises(ValueError, match="High price .* cannot be strictly less"):
        calculate_nsr(90.0, 100.0, 100.0)
    with pytest.raises(ValueError, match="Non-finite"):
        calculate_nsr(float("nan"), 90.0, 100.0)


def test_wilcoxon_operational_validity_floor():
    """Verify that N_r < 100 returns INSUFFICIENT_DATA and zero fabricated p-values (D-R002-12)."""
    # Create sample with N = 80 (< 100)
    rng = np.random.default_rng(42)
    x = rng.uniform(0.01, 0.02, size=80)
    y = rng.uniform(0.005, 0.01, size=80)

    res = paired_wilcoxon_signed_rank(
        x, y, contrast=ContrastType.LONDON_ASIAN,
        alternative=AlternativeType.GREATER, operational_floor=100
    )

    assert res.status == TestStatus.INSUFFICIENT_DATA
    assert math.isnan(res.p_value_raw)
    assert math.isnan(res.p_value_adj)
    assert math.isnan(res.rank_biserial_r)
    assert res.effective_pairs == 80
    assert "below operational validity floor (100)" in res.message


def test_wilcoxon_operational_validity_floor_pass():
    """Verify that N_r >= 100 computes valid asymptotic statistic and p-value."""
    rng = np.random.default_rng(42)
    x = rng.uniform(0.012, 0.025, size=150)
    y = rng.uniform(0.005, 0.015, size=150)

    res = paired_wilcoxon_signed_rank(
        x, y, contrast=ContrastType.LONDON_ASIAN,
        alternative=AlternativeType.GREATER, operational_floor=100
    )

    assert res.status == TestStatus.SUCCESS
    assert math.isfinite(res.p_value_raw)
    assert 0.0 <= res.p_value_raw <= 1.0
    assert math.isfinite(res.rank_biserial_r)
    assert res.rank_biserial_r > 0.0  # London > Asian


def test_wilcoxon_zero_differences_dropped():
    """Verify exact zero differences are dropped and tracked in zero_diff_count."""
    x = np.array([0.02] * 120 + [0.01] * 30)
    y = np.array([0.02] * 120 + [0.005] * 30)

    res = paired_wilcoxon_signed_rank(
        x, y, contrast=ContrastType.LONDON_ASIAN,
        alternative=AlternativeType.GREATER, operational_floor=25
    )

    assert res.num_pairs == 150
    assert res.zero_diff_count == 120
    assert res.effective_pairs == 30
    assert res.status == TestStatus.SUCCESS


def test_wilcoxon_rank_biserial_sign_convention():
    """Verify r_rb sign convention strictly matches D-R002-06."""
    # Complete dominance x > y
    x1 = np.arange(100, 250, dtype=np.float64)
    y1 = np.arange(0, 150, dtype=np.float64)
    res1 = paired_wilcoxon_signed_rank(
        x1, y1, contrast=ContrastType.LONDON_ASIAN,
        alternative=AlternativeType.GREATER, operational_floor=50
    )
    assert pytest.approx(res1.rank_biserial_r, abs=1e-6) == 1.0

    # Complete dominance y > x
    res2 = paired_wilcoxon_signed_rank(
        y1, x1, contrast=ContrastType.LONDON_ASIAN,
        alternative=AlternativeType.GREATER, operational_floor=50
    )
    assert pytest.approx(res2.rank_biserial_r, abs=1e-6) == -1.0

    # Exact symmetry
    diffs = np.array([1.0, -1.0] * 60)
    x3 = diffs + 10.0
    y3 = np.full(120, 10.0)
    res3 = paired_wilcoxon_signed_rank(
        x3, y3, contrast=ContrastType.LONDON_NY,
        alternative=AlternativeType.TWO_SIDED, operational_floor=50
    )
    assert pytest.approx(res3.rank_biserial_r, abs=1e-6) == 0.0


def test_wilcoxon_ties_handling():
    """Verify tied absolute differences use average mid-ranks and tie variance correction."""
    # Many tied differences
    x = np.array([1.01, 1.01, 1.01, 1.02, 1.02] * 30)
    y = np.array([1.00, 1.00, 1.00, 1.00, 1.00] * 30)
    res = paired_wilcoxon_signed_rank(
        x, y, contrast=ContrastType.LONDON_ASIAN,
        alternative=AlternativeType.GREATER, operational_floor=50
    )
    assert res.status == TestStatus.SUCCESS
    assert res.p_value_raw < 0.001


def test_wilcoxon_one_sided_vs_two_sided():
    """Verify difference between one-sided and two-sided p-values."""
    rng = np.random.default_rng(42)
    x = rng.normal(1.02, 0.05, size=150)
    y = rng.normal(1.00, 0.05, size=150)

    res_one = paired_wilcoxon_signed_rank(
        x, y, contrast=ContrastType.LONDON_ASIAN,
        alternative=AlternativeType.GREATER, operational_floor=100
    )
    res_two = paired_wilcoxon_signed_rank(
        x, y, contrast=ContrastType.LONDON_NY,
        alternative=AlternativeType.TWO_SIDED, operational_floor=100
    )

    # For positive z, two-sided p is 2 * one-sided p
    assert pytest.approx(res_two.p_value_raw, rel=1e-3) == 2.0 * res_one.p_value_raw


def test_holm_bonferroni_adjustment_m33():
    """Verify Holm-Bonferroni step-down on M=33 confirmatory family (D-R002-05)."""
    # 33 p-values
    raw_p = [0.0001 * (i + 1) for i in range(33)]
    adj_p = holm_bonferroni_adjustment(raw_p, alpha=0.01)

    assert len(adj_p) == 33
    # Smallest p has multiplier 33
    assert pytest.approx(adj_p[0]) == min(1.0, 0.0001 * 33)
    # Monotonicity check
    for i in range(32):
        assert adj_p[i] <= adj_p[i + 1]


def test_holm_bonferroni_nan_handling():
    """Verify NaN values in p-values are preserved without breaking Holm step-down."""
    raw_p = [0.001, float("nan"), 0.002, 0.005]
    adj_p = holm_bonferroni_adjustment(raw_p, alpha=0.01)

    assert math.isnan(adj_p[1])
    assert math.isfinite(adj_p[0])
    assert math.isfinite(adj_p[2])
    assert math.isfinite(adj_p[3])
