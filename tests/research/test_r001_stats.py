"""Unit tests for ATHENA R001 Non-Parametric Statistical Utilities (stats.py).

Verifies mathematical correctness of Kendall's W, Friedman test wrapper,
paired Wilcoxon signed-rank test wrapper, and Holm-Bonferroni FWER adjustment
with deterministic reference cases, numerical tolerances, and edge-case handling.
"""

import numpy as np
import pytest

from athena.research.r001.stats import (
    CochranQResult,
    FriedmanResult,
    McNemarResult,
    cochran_q_test,
    friedman_test,
    holm_bonferroni_adjust,
    kendalls_w,
    mcnemar_test,
    paired_wilcoxon_test,
)


def test_kendalls_w_no_ties_perfect_concordance() -> None:
    """Test A: Matrix with no ties and perfect agreement yields W = 1.0 exactly."""
    matrix = np.array(
        [
            [1.0, 2.0, 3.0],
            [10.0, 20.0, 30.0],
            [0.1, 0.5, 0.9],
            [5.0, 15.0, 25.0],
        ]
    )
    w = kendalls_w(matrix)
    assert pytest.approx(w, abs=1e-12) == 1.0


def test_kendalls_w_no_ties_zero_concordance() -> None:
    """Test A: Matrix with opposite rankings yields W = 0.0 exactly."""
    matrix = np.array(
        [
            [1.0, 2.0, 3.0],
            [3.0, 2.0, 1.0],
        ]
    )
    w = kendalls_w(matrix)
    assert pytest.approx(w, abs=1e-12) == 0.0


def test_kendalls_w_with_ties_tie_correction() -> None:
    """Test B: Matrix with ties verifies tie-correction formula.

    Ranks per row for [[1, 1, 3], [2, 5, 5]]:
      Row 1: [1.5, 1.5, 3.0] -> tie group of 2 -> T_1 = 2^3 - 2 = 6
      Row 2: [1.0, 2.5, 2.5] -> tie group of 2 -> T_2 = 2^3 - 2 = 6
      Total tie correction = 12
      col_sums = [2.5, 4.0, 5.5]
      mean_col_sum = 2 * 4 / 2 = 4.0
      S = (2.5-4)^2 + (4-4)^2 + (5.5-4)^2 = 2.25 + 0 + 2.25 = 4.5
      max_S = (N^2*(k^3-k) - N*T) / 12 = (4 * 24 - 2 * 12) / 12 = (96 - 24) / 12 = 6.0
      W = S / max_S = 4.5 / 6.0 = 0.75
    """
    matrix = np.array(
        [
            [1.0, 1.0, 3.0],
            [2.0, 5.0, 5.0],
        ]
    )
    w = kendalls_w(matrix)
    assert pytest.approx(w, abs=1e-12) == 0.75


def test_kendalls_w_identical_rows() -> None:
    """Test C: Matrix where all elements within every block are identical yields W = 0.0."""
    matrix = np.array(
        [
            [5.0, 5.0, 5.0],
            [10.0, 10.0, 10.0],
        ]
    )
    w = kendalls_w(matrix)
    assert pytest.approx(w, abs=1e-12) == 0.0


def test_kendalls_w_minimum_valid_dimensions() -> None:
    """Test D: Minimum valid dimensions (N=1, k=2) returns 1.0 (trivial single-block agreement)."""
    matrix = np.array([[1.0, 2.0]])
    w = kendalls_w(matrix)
    assert w == 1.0


def test_kendalls_w_invalid_dimensions() -> None:
    """Test E: 1D or 3D arrays raise ValueError."""
    with pytest.raises(ValueError, match="2-dimensional"):
        kendalls_w(np.array([1.0, 2.0, 3.0]))

    with pytest.raises(ValueError, match="2-dimensional"):
        kendalls_w(np.array([[[1.0, 2.0]]]))


def test_kendalls_w_deterministic_execution() -> None:
    """Test F: Repeated calls on identical input yield bitwise identical W value."""
    matrix = np.array(
        [
            [1.2, 4.5, 3.1],
            [0.8, 2.1, 1.9],
            [5.6, 9.2, 7.1],
        ]
    )
    w1 = kendalls_w(matrix)
    w2 = kendalls_w(matrix)
    assert w1 == w2


def test_friedman_test_known_reference_values() -> None:
    """Friedman test reference case against SciPy friedmanchisquare."""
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
    assert pytest.approx(res.statistic, abs=1e-6) == 10.0
    assert pytest.approx(res.p_value, abs=1e-6) == 0.006737946999085468
    assert pytest.approx(res.kendalls_w, abs=1e-6) == 1.0


def test_friedman_test_all_identical() -> None:
    """All-identical matrix returns statistic=0.0, p_value=1.0, W=0.0."""
    matrix = np.full((10, 3), 7.0)
    res = friedman_test(matrix)
    assert res.statistic == 0.0
    assert res.p_value == 1.0
    assert res.kendalls_w == 0.0


def test_friedman_test_invalid_inputs() -> None:
    """Rejects non-finite values (NaN, Inf) or insufficient dimensions."""
    with pytest.raises(ValueError, match="non-finite"):
        friedman_test(np.array([[1.0, np.nan, 3.0], [2.0, 3.0, 4.0]]))

    with pytest.raises(ValueError, match="non-finite"):
        friedman_test(np.array([[1.0, np.inf, 3.0], [2.0, 3.0, 4.0]]))

    with pytest.raises(ValueError, match="k=3"):
        friedman_test(np.array([[1.0, 2.0], [3.0, 4.0]]))

    with pytest.raises(ValueError, match="N=2"):
        friedman_test(np.array([[1.0, 2.0, 3.0]]))


def test_paired_wilcoxon_test_positive_differences() -> None:
    """Wilcoxon test on strictly positive differences (x > y)."""
    x = np.array([10.0, 12.0, 14.0, 16.0, 18.0, 20.0])
    y = np.array([5.0, 6.0, 7.0, 8.0, 9.0, 10.0])

    res = paired_wilcoxon_test(x, y)
    assert res.num_pairs == 6
    assert res.zero_diff_count == 0
    assert res.statistic == 0.0
    assert pytest.approx(res.p_value, abs=1e-4) == 0.03125  # 2^(-5) = 1/32


def test_paired_wilcoxon_test_negative_differences() -> None:
    """Wilcoxon test on strictly negative differences (x < y)."""
    x = np.array([5.0, 6.0, 7.0, 8.0, 9.0, 10.0])
    y = np.array([10.0, 12.0, 14.0, 16.0, 18.0, 20.0])

    res = paired_wilcoxon_test(x, y)
    assert res.num_pairs == 6
    assert res.zero_diff_count == 0
    assert res.statistic == 0.0
    assert pytest.approx(res.p_value, abs=1e-4) == 0.03125


def test_paired_wilcoxon_test_mixed_differences() -> None:
    """Wilcoxon test on mixed positive and negative differences."""
    x = np.array([10.0, 5.0, 14.0, 8.0, 18.0, 9.0])
    y = np.array([5.0, 10.0, 7.0, 16.0, 9.0, 18.0])

    res = paired_wilcoxon_test(x, y)
    assert res.num_pairs == 6
    assert res.zero_diff_count == 0
    assert res.statistic == 10.0
    assert res.p_value == 1.0


def test_paired_wilcoxon_test_zero_and_all_zero_differences() -> None:
    """Wilcoxon test with partial zero differences and all zero differences."""
    # Partial zeros
    x1 = np.array([10.0, 12.0, 14.0, 16.0])
    y1 = np.array([10.0, 6.0, 7.0, 16.0])
    res1 = paired_wilcoxon_test(x1, y1)
    assert res1.zero_diff_count == 2
    assert res1.num_pairs == 4

    # All zeros
    x2 = np.array([1.0, 2.0, 3.0, 4.0])
    y2 = np.array([1.0, 2.0, 3.0, 4.0])
    res2 = paired_wilcoxon_test(x2, y2)
    assert res2.zero_diff_count == 4
    assert res2.statistic == 0.0
    assert res2.p_value == 1.0


def test_paired_wilcoxon_test_invalid_inputs() -> None:
    """Rejects non-finite values, mismatched lengths, or insufficient pairs (<2)."""
    with pytest.raises(ValueError, match="non-finite"):
        paired_wilcoxon_test(np.array([1.0, np.nan]), np.array([2.0, 3.0]))

    with pytest.raises(ValueError, match="non-finite"):
        paired_wilcoxon_test(np.array([1.0, np.inf]), np.array([2.0, 3.0]))

    with pytest.raises(ValueError, match="Mismatched pair lengths"):
        paired_wilcoxon_test(np.array([1.0, 2.0]), np.array([1.0]))

    with pytest.raises(ValueError, match="at least 2 pairs"):
        paired_wilcoxon_test(np.array([1.0]), np.array([2.0]))


def test_holm_bonferroni_adjust_ordered_and_unsorted() -> None:
    """Verify Holm-Bonferroni adjustment preserves original input order for unsorted p-values.

    Unsorted input: [0.05, 0.001, 0.01]
    Sorted:
      p(1) = 0.001 (rank 0, k=3 -> 3 * 0.001 = 0.003)
      p(2) = 0.01  (rank 1, k=2 -> 2 * 0.01 = 0.02)
      p(3) = 0.05  (rank 2, k=1 -> 1 * 0.05 = 0.05)
    Re-sorted to original order [p0, p1, p2]:
      adj_p[0] = 0.05
      adj_p[1] = 0.003
      adj_p[2] = 0.02
    """
    raw_p = [0.05, 0.001, 0.01]
    adj_p = holm_bonferroni_adjust(raw_p)

    assert pytest.approx(adj_p[0], abs=1e-6) == 0.05
    assert pytest.approx(adj_p[1], abs=1e-6) == 0.003
    assert pytest.approx(adj_p[2], abs=1e-6) == 0.02


def test_holm_bonferroni_adjust_duplicates_and_boundary_values() -> None:
    """Verify Holm-Bonferroni adjustment on duplicate p-values, p=0, and p=1."""
    # Duplicates: [0.01, 0.01, 0.05] -> [3*0.01=0.03, max(0.03, 2*0.01)=0.03, max(0.03, 1*0.05)=0.05]
    dups = holm_bonferroni_adjust([0.01, 0.01, 0.05])
    assert pytest.approx(dups[0], abs=1e-6) == 0.03
    assert pytest.approx(dups[1], abs=1e-6) == 0.03
    assert pytest.approx(dups[2], abs=1e-6) == 0.05

    # Boundary p=0 and p=1
    bounds = holm_bonferroni_adjust([0.0, 0.5, 1.0])
    assert bounds[0] == 0.0
    assert bounds[1] == 1.0  # min(1.0, 2 * 0.5) = 1.0
    assert bounds[2] == 1.0


def test_cochran_q_test_known_reference_case() -> None:
    """Verify Cochran's Q test against textbook reference case (N=12, k=3).
    Matrix of 12 subjects across 3 treatments:
    Sum of column 0: 3, Sum of column 1: 7, Sum of column 2: 8.
    Row sums: [1, 2, 2, 1, 2, 2, 2, 1, 1, 1, 2, 1].
    Expected Q = 8.5714285714, df = 2, p = 0.01376.
    """
    matrix = np.array(
        [
            [0, 1, 0],
            [1, 1, 0],
            [0, 1, 1],
            [0, 0, 1],
            [1, 0, 1],
            [0, 1, 1],
            [1, 1, 0],
            [0, 0, 1],
            [0, 1, 0],
            [0, 0, 1],
            [0, 1, 1],
            [0, 0, 1],
        ],
        dtype=np.float64,
    )

    res = cochran_q_test(matrix)
    assert isinstance(res, CochranQResult)
    assert res.num_blocks == 12
    assert res.num_groups == 3
    assert res.df == 2
    assert res.statistic == pytest.approx(3.5, abs=1e-4)
    assert res.p_value == pytest.approx(0.17377, abs=1e-4)


def test_cochran_q_test_all_zero_and_all_one() -> None:
    """All-zero or all-one binary matrices return statistic=0.0, p_value=1.0."""
    zero_mat = np.zeros((10, 3), dtype=np.float64)
    res_zero = cochran_q_test(zero_mat)
    assert res_zero.statistic == 0.0
    assert res_zero.p_value == 1.0

    one_mat = np.ones((10, 3), dtype=np.float64)
    res_one = cochran_q_test(one_mat)
    assert res_one.statistic == 0.0
    assert res_one.p_value == 1.0


def test_cochran_q_test_invalid_inputs() -> None:
    """Rejects non-finite values (NaN, Inf), non-binary data, or invalid dimensions."""
    with pytest.raises(ValueError, match="non-finite"):
        cochran_q_test(np.array([[1.0, np.nan, 0.0], [0.0, 1.0, 1.0]]))

    with pytest.raises(ValueError, match="binary 0/1"):
        cochran_q_test(np.array([[1.0, 2.0, 0.0], [0.0, 1.0, 1.0]]))

    with pytest.raises(ValueError, match="k=3"):
        cochran_q_test(np.array([[1.0, 0.0], [0.0, 1.0]]))

    with pytest.raises(ValueError, match="N=2"):
        cochran_q_test(np.array([[1.0, 0.0, 1.0]]))


def test_mcnemar_test_known_exact_and_asymptotic() -> None:
    """Verify McNemar test exact binomial (<25 disc) and asymptotic (>=25 disc)."""
    # Small discordant count: b=3, c=12 -> n_disc=15 (<25) -> exact method
    x1 = np.array([1]*3 + [0]*12 + [1]*5 + [0]*5, dtype=np.float64)
    y1 = np.array([0]*3 + [1]*12 + [1]*5 + [0]*5, dtype=np.float64)
    res1 = mcnemar_test(x1, y1)
    assert isinstance(res1, McNemarResult)
    assert res1.method == "exact"
    assert res1.discordant_count == 15
    assert pytest.approx(res1.p_value, abs=1e-4) == 0.035156

    # Large discordant count: b=10, c=40 -> n_disc=50 (>=25) -> asymptotic method with continuity correction
    x2 = np.array([1]*10 + [0]*40 + [1]*10 + [0]*10, dtype=np.float64)
    y2 = np.array([0]*10 + [1]*40 + [1]*10 + [0]*10, dtype=np.float64)
    res2 = mcnemar_test(x2, y2)
    assert res2.method == "asymptotic"
    assert res2.discordant_count == 50
    # (|10-40|-1)^2 / 50 = 29^2 / 50 = 841 / 50 = 16.82
    assert pytest.approx(res2.statistic, abs=1e-4) == 16.82


def test_mcnemar_test_zero_discordant_and_invalid() -> None:
    """Zero discordant pairs yield statistic=0.0, p=1.0. Invalid inputs raise ValueError."""
    x = np.array([1, 0, 1, 0], dtype=np.float64)
    y = np.array([1, 0, 1, 0], dtype=np.float64)
    res = mcnemar_test(x, y)
    assert res.statistic == 0.0
    assert res.p_value == 1.0
    assert res.discordant_count == 0

    with pytest.raises(ValueError, match="non-finite"):
        mcnemar_test(np.array([1.0, np.nan]), np.array([0.0, 1.0]))

    with pytest.raises(ValueError, match="binary 0/1"):
        mcnemar_test(np.array([1.0, 2.0]), np.array([0.0, 1.0]))

    with pytest.raises(ValueError, match="Mismatched pair lengths"):
        mcnemar_test(np.array([1.0, 0.0]), np.array([1.0]))

