"""Unit tests for ATHENA R001 Non-Parametric Statistical Utilities (stats.py).

Verifies mathematical correctness of Kendall's W, Friedman test wrapper,
paired Wilcoxon signed-rank test wrapper, and Holm-Bonferroni FWER adjustment.
"""


import numpy as np
import pytest

from athena.research.r001.stats import (
    FriedmanResult,
    WilcoxonResult,
    friedman_test,
    holm_bonferroni_adjust,
    kendalls_w,
    paired_wilcoxon_test,
)


def test_kendalls_w_perfect_concordance() -> None:
    """Matrix where all raters/blocks agree on ranking should yield W = 1.0."""
    matrix = np.array(
        [
            [1.0, 2.0, 3.0],
            [10.0, 20.0, 30.0],
            [0.1, 0.5, 0.9],
            [5.0, 15.0, 25.0],
        ]
    )
    w = kendalls_w(matrix)
    assert pytest.approx(w, abs=1e-6) == 1.0


def test_kendalls_w_zero_concordance() -> None:
    """Matrix where ranks cancel out symmetrically should yield W near 0.0."""
    matrix = np.array(
        [
            [1.0, 2.0, 3.0],
            [3.0, 2.0, 1.0],
        ]
    )
    w = kendalls_w(matrix)
    assert pytest.approx(w, abs=1e-6) == 0.0


def test_kendalls_w_with_ties() -> None:
    """Matrix with tied values should execute tie correction without error."""
    matrix = np.array(
        [
            [1.0, 1.0, 3.0],
            [2.0, 5.0, 5.0],
            [4.0, 4.0, 4.0],
        ]
    )
    w = kendalls_w(matrix)
    assert 0.0 <= w <= 1.0


def test_kendalls_w_invalid_shape() -> None:
    """1D array or empty matrix should fail or return 0.0 appropriately."""
    with pytest.raises(ValueError, match="2-dimensional"):
        kendalls_w(np.array([1.0, 2.0, 3.0]))

    assert kendalls_w(np.zeros((0, 3))) == 0.0
    assert kendalls_w(np.zeros((5, 1))) == 0.0


def test_friedman_test_known_values() -> None:
    """Verify friedman_test wrapper returns valid FriedmanResult matching expected structure."""
    matrix = np.array(
        [
            [10.0, 15.0, 20.0],
            [12.0, 14.0, 19.0],
            [11.0, 16.0, 22.0],
            [13.0, 18.0, 21.0],
            [10.5, 15.5, 20.5],
        ]
    )
    res = friedman_test(matrix)
    assert isinstance(res, FriedmanResult)
    assert res.num_blocks == 5
    assert res.num_groups == 3
    assert res.statistic > 0.0
    assert 0.0 <= res.p_value <= 1.0
    assert 0.0 <= res.kendalls_w <= 1.0
    assert res.p_value < 0.01  # Perfect rank ordering across 5 blocks is highly significant


def test_friedman_test_identical_values() -> None:
    """All-identical matrix should return statistic=0.0, p_value=1.0, W=0.0 cleanly."""
    matrix = np.full((10, 3), 5.0)
    res = friedman_test(matrix)
    assert res.statistic == 0.0
    assert res.p_value == 1.0
    assert res.kendalls_w == 0.0


def test_friedman_test_invalid_inputs() -> None:
    """Rejects non-finite values or insufficient dimensions."""
    matrix_nan = np.array([[1.0, np.nan, 3.0], [2.0, 3.0, 4.0]])
    with pytest.raises(ValueError, match="non-finite"):
        friedman_test(matrix_nan)

    matrix_small_k = np.array([[1.0, 2.0], [3.0, 4.0]])
    with pytest.raises(ValueError, match="k=3"):
        friedman_test(matrix_small_k)

    matrix_small_n = np.array([[1.0, 2.0, 3.0]])
    with pytest.raises(ValueError, match="N=2"):
        friedman_test(matrix_small_n)


def test_paired_wilcoxon_test_normal() -> None:
    """Paired Wilcoxon on distinct series yields valid WilcoxonResult."""
    x = np.array([10.0, 12.0, 14.0, 16.0, 18.0, 20.0])
    y = np.array([5.0, 6.0, 7.0, 8.0, 9.0, 10.0])

    res = paired_wilcoxon_test(x, y)
    assert isinstance(res, WilcoxonResult)
    assert res.num_pairs == 6
    assert res.zero_diff_count == 0
    assert res.p_value < 0.05


def test_paired_wilcoxon_test_all_zero_diff() -> None:
    """Identical arrays should yield p_value=1.0 and zero_diff_count=N."""
    x = np.array([1.0, 2.0, 3.0, 4.0])
    y = np.array([1.0, 2.0, 3.0, 4.0])

    res = paired_wilcoxon_test(x, y)
    assert res.p_value == 1.0
    assert res.zero_diff_count == 4
    assert res.statistic == 0.0


def test_paired_wilcoxon_test_invalid() -> None:
    """Mismatched lengths or non-1D arrays raise ValueError."""
    with pytest.raises(ValueError, match="1D"):
        paired_wilcoxon_test(np.array([[1.0]]), np.array([[2.0]]))

    with pytest.raises(ValueError, match="Mismatched pair lengths"):
        paired_wilcoxon_test(np.array([1.0, 2.0]), np.array([1.0]))


def test_holm_bonferroni_adjust() -> None:
    """Verify Holm-Bonferroni step-down adjustment behavior."""
    # Empty
    assert holm_bonferroni_adjust([]) == []

    # Single p-value
    assert holm_bonferroni_adjust([0.03]) == [0.03]

    # Standard 3 p-values
    # p_raw = [0.005, 0.04, 0.02]
    # Sorted: p(1)=0.005 (rank 0, k=3 -> 3 * 0.005 = 0.015)
    #         p(2)=0.02  (rank 1, k=2 -> 2 * 0.02 = 0.04)
    #         p(3)=0.04  (rank 2, k=1 -> 1 * 0.04 = 0.04)
    raw_p = [0.005, 0.04, 0.02]
    adj_p = holm_bonferroni_adjust(raw_p)

    assert pytest.approx(adj_p[0], abs=1e-6) == 0.015
    assert pytest.approx(adj_p[1], abs=1e-6) == 0.04
    assert pytest.approx(adj_p[2], abs=1e-6) == 0.04
