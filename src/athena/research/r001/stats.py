"""Non-parametric statistical functions for ATHENA R001 Research Program.

Provides pure, deterministic statistical test wrappers and effect size calculators:
  - Kendall's W (Coefficient of Concordance for matched blocks)
  - Friedman Repeated-Measures Test wrapper
  - Paired Wilcoxon Signed-Rank Test wrapper with zero-difference handling
  - Holm-Bonferroni FWER Multiple-Testing Adjuster
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import scipy.stats as ss
from scipy.stats import rankdata


@dataclass(frozen=True)
class FriedmanResult:
    """Immutable result container for Friedman omnibus test."""

    statistic: float
    p_value: float
    kendalls_w: float
    num_blocks: int
    num_groups: int


@dataclass(frozen=True)
class WilcoxonResult:
    """Immutable result container for paired Wilcoxon signed-rank test."""

    statistic: float
    p_value: float
    num_pairs: int
    zero_diff_count: int


@dataclass(frozen=True)
class CochranQResult:
    """Immutable result container for Cochran's Q omnibus test."""

    statistic: float
    p_value: float
    df: int
    num_blocks: int
    num_groups: int


@dataclass(frozen=True)
class McNemarResult:
    """Immutable result container for McNemar's test on paired binary observations."""

    statistic: float
    p_value: float
    num_pairs: int
    discordant_count: int
    method: str



def kendalls_w(matrix: np.ndarray) -> float:
    """Calculate Kendall's W (Coefficient of Concordance) for an N x k matrix of matched observations.

    Parameters:
        matrix: N x k numpy array where N is the number of blocks (trading days)
                and k is the number of matched groups (sessions, k >= 2).

    Returns:
        Kendall's W statistic in [0.0, 1.0].
    """
    if matrix.ndim != 2:
        raise ValueError(f"Matrix must be 2-dimensional (N x k), got shape {matrix.shape}")

    n, k = matrix.shape
    if n < 1 or k < 2:
        return 0.0

    # Rank observations within each block (row-wise)
    ranks = np.zeros_like(matrix, dtype=np.float64)
    tie_corrections = 0.0

    for i in range(n):
        row = matrix[i]
        row_ranks = rankdata(row, method="average")
        ranks[i] = row_ranks

        # Compute tie correction T_i = sum(t^3 - t) for tied groups in row i
        _, counts = np.unique(row_ranks, return_counts=True)
        tied_counts = counts[counts > 1]
        if len(tied_counts) > 0:
            tie_corrections += float(np.sum(tied_counts**3 - tied_counts))

    col_sums = ranks.sum(axis=0)
    mean_col_sum = n * (k + 1) / 2.0
    s_stat = float(np.sum((col_sums - mean_col_sum) ** 2))

    max_s = (n**2 * (k**3 - k) - n * tie_corrections) / 12.0
    if max_s <= 1e-12:
        return 0.0

    w_val = s_stat / max_s
    return max(0.0, min(1.0, float(w_val)))


def friedman_test(matrix: np.ndarray) -> FriedmanResult:
    """Execute Friedman repeated-measures test across N matched blocks and k groups.

    Parameters:
        matrix: N x k numpy array of matched session metrics across N trading days.

    Returns:
        FriedmanResult containing statistic, p_value, kendalls_w, num_blocks, num_groups.
    """
    if matrix.ndim != 2:
        raise ValueError(f"Matrix must be 2D N x k array, got shape {matrix.shape}")

    n, k = matrix.shape
    if k < 3:
        raise ValueError(f"Friedman test requires at least k=3 groups, got k={k}")

    if n < 2:
        raise ValueError(f"Friedman test requires at least N=2 matched blocks, got N={n}")

    # Verify input finite
    if not np.isfinite(matrix).all():
        raise ValueError("Matrix contains non-finite values (NaN or Inf)")

    # Execute SciPy friedmanchisquare across columns (each column is a group)
    samples = [matrix[:, col] for col in range(k)]

    # Check if all observations across all groups are identical
    if np.all(matrix == matrix[0, 0]):
        return FriedmanResult(statistic=0.0, p_value=1.0, kendalls_w=0.0, num_blocks=n, num_groups=k)

    res = ss.friedmanchisquare(*samples)
    w = kendalls_w(matrix)

    stat_val = float(res.statistic)
    p_val = float(res.pvalue)

    if math.isnan(stat_val) or math.isnan(p_val):
        stat_val = 0.0
        p_val = 1.0

    return FriedmanResult(
        statistic=stat_val,
        p_value=p_val,
        kendalls_w=w,
        num_blocks=n,
        num_groups=k,
    )


def paired_wilcoxon_test(x: np.ndarray, y: np.ndarray) -> WilcoxonResult:
    """Execute paired Wilcoxon signed-rank test between matched 1D samples x and y.

    Handles zero-differences gracefully and fails closed on invalid input.
    """
    if x.ndim != 1 or y.ndim != 1:
        raise ValueError(f"x and y must be 1D arrays, got shapes {x.shape} and {y.shape}")

    if len(x) != len(y):
        raise ValueError(f"Mismatched pair lengths: len(x)={len(x)} != len(y)={len(y)}")

    n = len(x)
    if n < 2:
        raise ValueError(f"Paired Wilcoxon requires at least 2 pairs, got {n}")

    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("Inputs contain non-finite values (NaN or Inf)")

    diffs = x - y
    zero_diff_count = int(np.sum(diffs == 0.0))

    if zero_diff_count == n:
        # All differences are zero
        return WilcoxonResult(statistic=0.0, p_value=1.0, num_pairs=n, zero_diff_count=zero_diff_count)

    try:
        res = ss.wilcoxon(x, y, zero_method="wilcox", correction=False, alternative="two-sided")
        stat_val = float(res.statistic)
        p_val = float(res.pvalue)
        if math.isnan(stat_val) or math.isnan(p_val):
            stat_val = 0.0
            p_val = 1.0
    except ValueError:
        # Occurs if zero_method leaves zero non-zero differences
        stat_val = 0.0
        p_val = 1.0

    return WilcoxonResult(
        statistic=stat_val,
        p_value=p_val,
        num_pairs=n,
        zero_diff_count=zero_diff_count,
    )


def holm_bonferroni_adjust(p_values: Sequence[float]) -> list[float]:
    """Apply Holm-Bonferroni step-down procedure to adjust raw p-values for family-wise error rate control.

    Parameters:
        p_values: Sequence of raw p-values.

    Returns:
        List of adjusted p-values in the original input order.
    """
    m = len(p_values)
    if m == 0:
        return []
    if m == 1:
        return [min(1.0, max(0.0, p_values[0]))]

    # Create indexed list to preserve input order
    indexed_p = sorted(enumerate(p_values), key=lambda x: x[1])

    adjusted_indexed: list[tuple[int, float]] = []
    cum_max = 0.0

    for rank_idx, (orig_idx, p_val) in enumerate(indexed_p):
        k = m - rank_idx
        adj_p = min(1.0, max(0.0, float(k * p_val)))
        cum_max = max(cum_max, adj_p)
        adjusted_indexed.append((orig_idx, cum_max))

    # Re-sort back to original order
    adjusted_indexed.sort(key=lambda x: x[0])
    return [p for _, p in adjusted_indexed]


def cochran_q_test(matrix: np.ndarray) -> CochranQResult:
    """Execute Cochran's Q test across N matched blocks and k binary groups (k >= 3).

    Formula:
        Q = (k - 1) * [ k * sum(C_j^2) - (sum C_j)^2 ] / [ k * sum(R_i) - sum(R_i^2) ]
        where C_j is column sum for group j, and R_i is row sum for block i.

    Parameters:
        matrix: N x k numpy array of binary observations (0 or 1).

    Returns:
        CochranQResult containing statistic, p_value, df, num_blocks, num_groups.
    """
    if matrix.ndim != 2:
        raise ValueError(f"Matrix must be 2D N x k array, got shape {matrix.shape}")

    n, k = matrix.shape
    if k < 3:
        raise ValueError(f"Cochran Q test requires at least k=3 groups, got k={k}")

    if n < 2:
        raise ValueError(f"Cochran Q test requires at least N=2 matched blocks, got N={n}")

    if not np.isfinite(matrix).all():
        raise ValueError("Matrix contains non-finite values (NaN or Inf)")

    if not np.isin(matrix, [0, 1]).all():
        raise ValueError("Cochran Q test requires binary 0/1 observations")

    c_j = np.sum(matrix, axis=0, dtype=np.float64)
    r_i = np.sum(matrix, axis=1, dtype=np.float64)

    sum_c = np.sum(c_j)
    sum_c_sq = np.sum(c_j**2)
    sum_r = np.sum(r_i)
    sum_r_sq = np.sum(r_i**2)

    denom = float(k * sum_r - sum_r_sq)
    if denom <= 1e-12:
        # Zero row-wise variance (all rows are all-0 or all-1)
        return CochranQResult(statistic=0.0, p_value=1.0, df=k - 1, num_blocks=n, num_groups=k)

    num = float((k - 1) * (k * sum_c_sq - sum_c**2))
    q_stat = max(0.0, float(num / denom))
    df_val = k - 1
    p_val = float(ss.chi2.sf(q_stat, df=df_val))

    if math.isnan(q_stat) or math.isnan(p_val):
        q_stat = 0.0
        p_val = 1.0

    return CochranQResult(
        statistic=q_stat,
        p_value=p_val,
        df=df_val,
        num_blocks=n,
        num_groups=k,
    )


def mcnemar_test(x: np.ndarray, y: np.ndarray, exact_threshold: int = 25) -> McNemarResult:
    """Execute McNemar's test for paired binary observations x and y.

    Parameters:
        x, y: 1D numpy arrays of binary observations (0 or 1) of length N.
        exact_threshold: Minimum discordant pair count (b + c) to use asymptotic chi-square.
                         Below threshold, uses exact binomial test.

    Returns:
        McNemarResult container.
    """
    if x.ndim != 1 or y.ndim != 1:
        raise ValueError(f"x and y must be 1D arrays, got shapes {x.shape} and {y.shape}")

    if len(x) != len(y):
        raise ValueError(f"Mismatched pair lengths: len(x)={len(x)} != len(y)={len(y)}")

    n = len(x)
    if n < 2:
        raise ValueError(f"McNemar test requires at least 2 pairs, got {n}")

    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("Inputs contain non-finite values (NaN or Inf)")

    if not np.isin(x, [0, 1]).all() or not np.isin(y, [0, 1]).all():
        raise ValueError("McNemar test requires binary 0/1 observations")

    b = int(np.sum((x == 1) & (y == 0)))
    c = int(np.sum((x == 0) & (y == 1)))
    n_disc = b + c

    if n_disc == 0:
        return McNemarResult(statistic=0.0, p_value=1.0, num_pairs=n, discordant_count=0, method="exact")

    if n_disc < exact_threshold:
        # Exact binomial test under H0: p=0.5
        b_res = ss.binomtest(b, n_disc, p=0.5)
        stat_val = float(min(b, c))
        p_val = float(b_res.pvalue)
        method_str = "exact"
    else:
        # Asymptotic chi-square test with Edwards continuity correction
        chi2 = float(((abs(b - c) - 1.0) ** 2) / float(n_disc))
        stat_val = float(max(0.0, chi2))
        p_val = float(ss.chi2.sf(stat_val, df=1))
        method_str = "asymptotic"

    if math.isnan(stat_val) or math.isnan(p_val):
        stat_val = 0.0
        p_val = 1.0

    return McNemarResult(
        statistic=stat_val,
        p_value=p_val,
        num_pairs=n,
        discordant_count=n_disc,
        method=method_str,
    )

