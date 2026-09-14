"""Unit tests for ATHENA R002 Hierarchy Classification (D-R002-09)."""

from athena.research.r002.hierarchy import classify_hierarchy_pattern
from athena.research.r002.models import (
    AlternativeType,
    BCaConfidenceInterval,
    BootstrapStatus,
    ContrastType,
    HierarchyPattern,
    TestStatus,
    WilcoxonContrastResult,
)


def make_contrast_res(
    contrast: ContrastType,
    p_adj: float,
    r_rb: float,
    alt: AlternativeType = AlternativeType.GREATER,
) -> WilcoxonContrastResult:
    """Helper to construct WilcoxonContrastResult."""
    return WilcoxonContrastResult(
        contrast=contrast,
        alternative=alt,
        statistic=1000.0,
        p_value_raw=p_adj,
        p_value_adj=p_adj,
        rank_biserial_r=r_rb,
        median_diff=0.001,
        median_ratio=1.5,
        num_pairs=150,
        effective_pairs=150,
        zero_diff_count=0,
        status=TestStatus.SUCCESS,
    )


def test_dual_peak_parity_over_asia():
    """Verify Pattern 3: Dual Peak Parity over Asia (D-R002-09)."""
    l_a = make_contrast_res(ContrastType.LONDON_ASIAN, p_adj=0.0001, r_rb=0.45)
    ny_a = make_contrast_res(ContrastType.NY_ASIAN, p_adj=0.0002, r_rb=0.40)
    # L vs NY non-significant
    l_ny = make_contrast_res(ContrastType.LONDON_NY, p_adj=0.35, r_rb=0.05, alt=AlternativeType.TWO_SIDED)

    pattern, interp = classify_hierarchy_pattern(l_a, ny_a, l_ny)
    assert pattern == HierarchyPattern.DUAL_PEAK_PARITY
    assert "Dual Peak Parity over Asia" in interp
    assert "does NOT constitute proof of mathematical equality" in interp


def test_london_dominant_hierarchy():
    """Verify Pattern 1: London-Dominant Western Hierarchy."""
    l_a = make_contrast_res(ContrastType.LONDON_ASIAN, p_adj=0.0001, r_rb=0.55)
    ny_a = make_contrast_res(ContrastType.NY_ASIAN, p_adj=0.0001, r_rb=0.30)
    l_ny = make_contrast_res(ContrastType.LONDON_NY, p_adj=0.002, r_rb=0.25, alt=AlternativeType.TWO_SIDED)

    ci = BCaConfidenceInterval(
        lower=0.10, upper=0.40, point_estimate=0.25, status=BootstrapStatus.VALID
    )
    pattern, interp = classify_hierarchy_pattern(l_a, ny_a, l_ny, l_ny_ci=ci)
    assert pattern == HierarchyPattern.LONDON_DOMINANT
    assert "London > NY > Asian" in interp


def test_ny_dominant_hierarchy():
    """Verify Pattern 2: New York-Dominant Western Hierarchy."""
    l_a = make_contrast_res(ContrastType.LONDON_ASIAN, p_adj=0.0001, r_rb=0.30)
    ny_a = make_contrast_res(ContrastType.NY_ASIAN, p_adj=0.0001, r_rb=0.55)
    l_ny = make_contrast_res(ContrastType.LONDON_NY, p_adj=0.002, r_rb=-0.25, alt=AlternativeType.TWO_SIDED)

    ci = BCaConfidenceInterval(
        lower=-0.40, upper=-0.10, point_estimate=-0.25, status=BootstrapStatus.VALID
    )
    pattern, interp = classify_hierarchy_pattern(l_a, ny_a, l_ny, l_ny_ci=ci)
    assert pattern == HierarchyPattern.NY_DOMINANT
    assert "NY > London > Asian" in interp


def test_single_session_and_no_hierarchy():
    """Verify Pattern 4 (Single Session) and Pattern 5 (No Hierarchy)."""
    # Pattern 4
    l_a = make_contrast_res(ContrastType.LONDON_ASIAN, p_adj=0.001, r_rb=0.40)
    ny_a = make_contrast_res(ContrastType.NY_ASIAN, p_adj=0.50, r_rb=0.05)
    l_ny = make_contrast_res(ContrastType.LONDON_NY, p_adj=0.01, r_rb=0.35, alt=AlternativeType.TWO_SIDED)

    pattern4, _ = classify_hierarchy_pattern(l_a, ny_a, l_ny)
    assert pattern4 == HierarchyPattern.SINGLE_SESSION_DOMINANT

    # Pattern 5
    l_a_null = make_contrast_res(ContrastType.LONDON_ASIAN, p_adj=0.50, r_rb=0.02)
    ny_a_null = make_contrast_res(ContrastType.NY_ASIAN, p_adj=0.60, r_rb=0.01)
    pattern5, _ = classify_hierarchy_pattern(l_a_null, ny_a_null, l_ny)
    assert pattern5 == HierarchyPattern.NO_HIERARCHY
