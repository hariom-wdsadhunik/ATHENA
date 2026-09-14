"""Unit tests for ATHENA R002 Domain Models."""

from datetime import date

import pytest
from pydantic import ValidationError

from athena.research.r002.models import (
    AlternativeType,
    BCaConfidenceInterval,
    BootstrapStatus,
    ContrastType,
    PercentileConfidenceInterval,
    SessionTriplet,
    TestStatus,
    WilcoxonContrastResult,
)


def test_session_triplet_immutability():
    """Test SessionTriplet creation and immutability (frozen=True)."""
    triplet = SessionTriplet(
        trading_date=date(2025, 1, 15),
        asian_nsr=0.0050,
        london_nsr=0.0085,
        ny_nsr=0.0078,
    )
    assert triplet.trading_date == date(2025, 1, 15)
    assert triplet.asian_nsr == 0.0050
    assert triplet.london_nsr == 0.0085
    assert triplet.ny_nsr == 0.0078

    with pytest.raises(ValidationError):
        triplet.asian_nsr = 0.0100  # type: ignore[misc]


def test_wilcoxon_contrast_result_model():
    """Test WilcoxonContrastResult fields and serialization."""
    res = WilcoxonContrastResult(
        contrast=ContrastType.LONDON_ASIAN,
        alternative=AlternativeType.GREATER,
        statistic=15420.0,
        p_value_raw=0.0001,
        p_value_adj=0.0033,
        rank_biserial_r=0.452,
        median_diff=0.0032,
        median_ratio=1.65,
        num_pairs=200,
        effective_pairs=195,
        zero_diff_count=5,
        status=TestStatus.SUCCESS,
    )
    assert res.contrast == ContrastType.LONDON_ASIAN
    assert res.effective_pairs == 195
    assert res.status == TestStatus.SUCCESS
    d = res.model_dump()
    assert d["rank_biserial_r"] == 0.452


def test_bca_and_percentile_models():
    """Test BCa and Percentile confidence interval containers."""
    bca = BCaConfidenceInterval(
        lower=0.31,
        upper=0.58,
        point_estimate=0.45,
        confidence_level=0.95,
        status=BootstrapStatus.VALID,
    )
    assert bca.status == BootstrapStatus.VALID
    assert bca.lower == 0.31

    deg_bca = BCaConfidenceInterval(
        lower=None,
        upper=None,
        point_estimate=0.45,
        status=BootstrapStatus.DEGENERATE,
        message="Jackknife acceleration undefined.",
    )
    assert deg_bca.status == BootstrapStatus.DEGENERATE
    assert deg_bca.lower is None

    perc = PercentileConfidenceInterval(
        lower=0.30,
        upper=0.59,
        point_estimate=0.45,
        is_auxiliary_diagnostic=True,
    )
    assert perc.is_auxiliary_diagnostic is True
