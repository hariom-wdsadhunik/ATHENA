"""Hierarchy Pattern Classification and Epistemological Interpretation for ATHENA R002.

Enforces D-R002-09:
  - Strictly distinguishes objective statistical test evidence from composite hierarchy interpretation.
  - Ensures each pairwise contrast remains independently interpretable.
  - Does NOT imply that failure to reject London-vs-NY constitutes proof of mathematical equality.
"""

from athena.research.r002.models import (
    BCaConfidenceInterval,
    HierarchyPattern,
    WilcoxonContrastResult,
)


def classify_hierarchy_pattern(
    l_a: WilcoxonContrastResult,
    ny_a: WilcoxonContrastResult,
    l_ny: WilcoxonContrastResult,
    l_ny_ci: BCaConfidenceInterval | None = None,
    alpha: float = 0.01,
) -> tuple[HierarchyPattern, str]:
    """Classify the collective hierarchy pattern across the three pairwise contrasts.

    Args:
        l_a: Result for London vs Asian contrast (one-sided greater).
        ny_a: Result for New York vs Asian contrast (one-sided greater).
        l_ny: Result for London vs New York contrast (two-sided).
        l_ny_ci: Optional BCa confidence interval for London vs New York r_rb.
        alpha: Adjusted significance threshold (default 0.01).

    Returns:
        Tuple of (HierarchyPattern enum, human-readable scientific interpretation).
    """
    l_a_sig = l_a.p_value_adj < alpha and l_a.rank_biserial_r > 0.0
    ny_a_sig = ny_a.p_value_adj < alpha and ny_a.rank_biserial_r > 0.0

    # Evaluate London vs New York
    l_ny_p_sig = l_ny.p_value_adj < alpha
    ci_crosses_zero = False
    if l_ny_ci is not None and l_ny_ci.lower is not None and l_ny_ci.upper is not None:
        ci_crosses_zero = l_ny_ci.lower <= 0.0 <= l_ny_ci.upper

    # Case 1: Both Western sessions dominate Asia
    if l_a_sig and ny_a_sig:
        if l_ny_p_sig and l_ny.rank_biserial_r > 0.0 and not ci_crosses_zero:
            pattern = HierarchyPattern.LONDON_DOMINANT
            interp = (
                "London-Dominant Western Hierarchy: London volatility systematically exceeds Asian "
                f"(r_rb={l_a.rank_biserial_r:+.3f}, p_adj={l_a.p_value_adj:.2e}) and NY volatility "
                f"exceeds Asian (r_rb={ny_a.rank_biserial_r:+.3f}, p_adj={ny_a.p_value_adj:.2e}), "
                f"with London significantly exceeding New York (r_rb={l_ny.rank_biserial_r:+.3f}, "
                f"p_adj={l_ny.p_value_adj:.2e}). Ordering: London > NY > Asian."
            )
        elif l_ny_p_sig and l_ny.rank_biserial_r < 0.0 and not ci_crosses_zero:
            pattern = HierarchyPattern.NY_DOMINANT
            interp = (
                "New York-Dominant Western Hierarchy: Both Western sessions exceed Asian volatility, "
                f"with New York significantly exceeding London (r_rb={l_ny.rank_biserial_r:+.3f}, "
                f"p_adj={l_ny.p_value_adj:.2e}). Ordering: NY > London > Asian."
            )
        else:
            pattern = HierarchyPattern.DUAL_PEAK_PARITY
            interp = (
                "Dual Peak Parity over Asia: Both London and New York significantly dominate Asian session "
                f"volatility (London vs Asian p_adj={l_a.p_value_adj:.2e}; NY vs Asian p_adj={ny_a.p_value_adj:.2e}). "
                "No statistically significant directional contrast detected between London and New York "
                f"(r_rb={l_ny.rank_biserial_r:+.3f}, p_adj={l_ny.p_value_adj:.2e}). "
                "NOTE: Failure to detect a directional contrast between London and New York indicates "
                "empirical indistinguishability under the tested sample and does NOT constitute proof of "
                "mathematical equality."
            )
        return pattern, interp

    # Case 2: Only one Western session dominates Asia
    if l_a_sig or ny_a_sig:
        pattern = HierarchyPattern.SINGLE_SESSION_DOMINANT
        dominant_sess = "London" if l_a_sig else "New York"
        interp = (
            f"Single Session Dominance: Only {dominant_sess} demonstrates statistically significant "
            f"dominance over Asian session volatility at alpha={alpha}. The secondary Western session "
            "did not achieve significance after Holm adjustment."
        )
        return pattern, interp

    # Case 3: Neither session dominates Asia
    pattern = HierarchyPattern.NO_HIERARCHY
    interp = (
        "No Session Volatility Hierarchy: Neither London nor New York demonstrated statistically "
        f"significant volatility dominance over the Asian session after Holm adjustment at alpha={alpha}."
    )
    return pattern, interp
