"""Non-parametric statistical machinery for ATHENA R002 Research Program.

Provides pure, deterministic statistical test functions:
  - Normalized Session Range (NSR) calculation
  - Paired Wilcoxon Signed-Rank Test with operational validity floor enforcement
  - Standardized rank-biserial correlation (r_rb)
  - Holm-Bonferroni FWER multiple-testing adjustment
"""

import math
from collections.abc import Sequence

import numpy as np
from scipy.stats import norm, rankdata

from athena.research.r002.models import (
    AlternativeType,
    ContrastType,
    TestStatus,
    WilcoxonContrastResult,
)


def calculate_nsr(high: float, low: float, open_price: float) -> float:
    """Calculate Normalized Session Range (NSR): (High - Low) / Open.

    Args:
        high: Session high price.
        low: Session low price.
        open_price: Session opening price.

    Returns:
        Scale-free normalized range in [0.0, inf).
    """
    if not (math.isfinite(high) and math.isfinite(low) and math.isfinite(open_price)):
        raise ValueError(f"Non-finite price inputs: high={high}, low={low}, open={open_price}")
    if open_price <= 0.0:
        raise ValueError(f"Open price must be strictly positive, got {open_price}")
    if high < low:
        raise ValueError(f"High price ({high}) cannot be strictly less than low price ({low})")

    return float((high - low) / open_price)


def paired_wilcoxon_signed_rank(
    x: np.ndarray,
    y: np.ndarray,
    contrast: ContrastType,
    alternative: AlternativeType = AlternativeType.GREATER,
    operational_floor: int = 100,
) -> WilcoxonContrastResult:
    """Execute paired Wilcoxon signed-rank test on matched observations x and y.

    Enforces D-R002-03 (one-sided/two-sided alternative), D-R002-06 (r_rb sign convention),
    and D-R002-12 (operational validity floor N_r >= 100).

    Args:
        x: First session NSR array of shape (N,).
        y: Second session NSR array of shape (N,).
        contrast: Canonical contrast type.
        alternative: One-sided ('greater') or two-sided ('two-sided').
        operational_floor: Operational validity floor for non-zero pairs (default 100).

    Returns:
        WilcoxonContrastResult with exact test statistics, p-values, and effect sizes.
    """
    x_arr = np.asarray(x, dtype=np.float64)
    y_arr = np.asarray(y, dtype=np.float64)

    if x_arr.ndim != 1 or y_arr.ndim != 1:
        raise ValueError(f"Inputs must be 1D arrays, got shapes {x_arr.shape} and {y_arr.shape}")
    if len(x_arr) != len(y_arr):
        raise ValueError(f"Mismatched pair lengths: len(x)={len(x_arr)} != len(y)={len(y_arr)}")
    if not (np.isfinite(x_arr).all() and np.isfinite(y_arr).all()):
        raise ValueError("Inputs contain non-finite values (NaN or Inf)")

    n_total = len(x_arr)
    diffs = x_arr - y_arr
    nonzero_mask = diffs != 0.0
    n_r = int(np.sum(nonzero_mask))
    zero_diff_count = n_total - n_r

    # Calculate raw median paired difference
    median_diff = float(np.median(diffs)) if n_total > 0 else 0.0

    # Calculate median ratio where y > 0
    valid_denom = y_arr > 0.0
    if np.any(valid_denom):
        median_ratio: float | None = float(np.median(x_arr[valid_denom] / y_arr[valid_denom]))
    else:
        median_ratio = None

    # Check operational validity floor (D-R002-12)
    if n_r < operational_floor:
        return WilcoxonContrastResult(
            contrast=contrast,
            alternative=alternative,
            statistic=0.0,
            p_value_raw=float("nan"),
            p_value_adj=float("nan"),
            rank_biserial_r=float("nan"),
            median_diff=median_diff,
            median_ratio=median_ratio,
            num_pairs=n_total,
            effective_pairs=n_r,
            zero_diff_count=zero_diff_count,
            status=TestStatus.INSUFFICIENT_DATA,
            message=(
                f"Effective sample size N_r={n_r} below operational validity floor "
                f"({operational_floor}). Zero p-values fabricated."
            ),
        )

    # 1. Rank absolute non-zero differences with average mid-ranks for ties
    abs_nonzero = np.abs(diffs[nonzero_mask])
    ranks = rankdata(abs_nonzero, method="average")

    pos_mask = diffs[nonzero_mask] > 0.0
    w_plus = float(np.sum(ranks[pos_mask]))
    w_minus = float(np.sum(ranks[~pos_mask]))

    total_rank_sum = n_r * (n_r + 1) / 2.0
    # D-R002-06: r_rb = (W+ - W-) / (W+ + W-) in [-1.0, +1.0]
    r_rb = 0.0 if total_rank_sum <= 0.0 else float((w_plus - w_minus) / total_rank_sum)

    # 2. Asymptotic normal approximation with continuity correction and tie variance adjustment
    mu_w = n_r * (n_r + 1) / 4.0

    # Tie correction term: sum(t^3 - t)
    _, counts = np.unique(ranks, return_counts=True)
    tied_counts = counts[counts > 1]
    tie_term = float(np.sum(tied_counts**3 - tied_counts)) if len(tied_counts) > 0 else 0.0

    sigma_sq = (n_r * (n_r + 1) * (2 * n_r + 1) - 0.5 * tie_term) / 24.0
    if sigma_sq <= 1e-12:
        z_stat = 0.0
    else:
        sigma_w = math.sqrt(sigma_sq)
        diff_from_mean = w_plus - mu_w
        if abs(diff_from_mean) <= 0.5:
            z_stat = 0.0
        else:
            # Continuity correction towards the mean
            cc = 0.5 if diff_from_mean > 0 else -0.5
            z_stat = float((diff_from_mean - cc) / sigma_w)

    # 3. Compute p-value according to ratified directionality (D-R002-03)
    if alternative == AlternativeType.GREATER:
        p_val = float(norm.sf(z_stat))
    else:  # TWO_SIDED
        p_val = float(2.0 * norm.sf(abs(z_stat)))

    p_val = max(0.0, min(1.0, p_val))

    return WilcoxonContrastResult(
        contrast=contrast,
        alternative=alternative,
        statistic=w_plus,
        p_value_raw=p_val,
        p_value_adj=p_val,  # Initial raw p-value; orchestrator applies Holm adjustment
        rank_biserial_r=r_rb,
        median_diff=median_diff,
        median_ratio=median_ratio,
        num_pairs=n_total,
        effective_pairs=n_r,
        zero_diff_count=zero_diff_count,
        status=TestStatus.SUCCESS,
        message="",
    )


def holm_bonferroni_adjustment(p_values: Sequence[float], alpha: float = 0.01) -> list[float]:
    """Execute step-down Holm-Bonferroni FWER adjustment across M hypothesis tests (D-R002-05).

    Args:
        p_values: Sequence of raw p-values of length M.
        alpha: Target Family-Wise Error Rate (default 0.01).

    Returns:
        List of Holm-adjusted p-values in original sequence order.
    """
    m = len(p_values)
    if m == 0:
        return []

    # Separate valid finite p-values from non-finite/NaN p-values
    valid_indices: list[int] = []
    valid_p: list[float] = []

    for i, p in enumerate(p_values):
        if math.isfinite(p):
            valid_indices.append(i)
            valid_p.append(float(p))

    m_valid = len(valid_p)
    adjusted_out = [float("nan")] * m

    if m_valid == 0:
        return adjusted_out

    # Sort valid p-values ascending
    sort_order = np.argsort(valid_p)
    sorted_p = [valid_p[idx] for idx in sort_order]

    # Holm-Bonferroni step-down: p_adj(i) = min(1.0, max_{j <= i} (M - j + 1) * p(j))
    cum_max = 0.0
    sorted_adj: list[float] = []
    for rank_idx, p_val in enumerate(sorted_p):
        multiplier = m - rank_idx  # Multiplier based on total confirmatory family M
        val = p_val * multiplier
        cum_max = max(cum_max, val)
        sorted_adj.append(min(1.0, cum_max))

    # Map back to original indices
    for orig_sort_idx, adj_p in zip(sort_order, sorted_adj, strict=True):
        orig_idx = valid_indices[orig_sort_idx]
        adjusted_out[orig_idx] = float(adj_p)

    return adjusted_out
