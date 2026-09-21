"""ATHENA Research Common Infrastructure.

Exposes shared, reusable components for causal market research programs.
"""

from athena.research.common.exceptions import (
    ExcessiveMissingDataError,
    InsufficientObservationsError,
    InsufficientPreSampleError,
    InvalidPriceError,
    TimestampOrderError,
    UnsupportedScaleError,
)
from athena.research.common.scale import (
    AnnualizationConfig,
    BipowerVariationEstimator,
    RealizedVarianceEstimator,
    ScaleBar,
    ScaleDefinition,
    ScaleEstimator,
    ScaleEstimatorResult,
    ScaleProvenance,
    VarianceScalingEstimator,
    VarianceScalingResult,
    VolatilitySignatureAnalyzer,
    VolatilitySignatureResult,
)
from athena.research.common.volatility import (
    CALCULATION_VERSION,
    CANONICAL_MINIMUM_WARMUP_DAYS,
    CausalATRCalculator,
    CausalATRProvenance,
    DailyBar,
    PreSampleWindowConfig,
    extract_daily_bar,
)

__all__ = [
    "CALCULATION_VERSION",
    "CANONICAL_MINIMUM_WARMUP_DAYS",
    "AnnualizationConfig",
    "BipowerVariationEstimator",
    "CausalATRCalculator",
    "CausalATRProvenance",
    "DailyBar",
    "ExcessiveMissingDataError",
    "InsufficientObservationsError",
    "InsufficientPreSampleError",
    "InvalidPriceError",
    "PreSampleWindowConfig",
    "RealizedVarianceEstimator",
    "ScaleBar",
    "ScaleDefinition",
    "ScaleEstimator",
    "ScaleEstimatorResult",
    "ScaleProvenance",
    "TimestampOrderError",
    "UnsupportedScaleError",
    "VarianceScalingEstimator",
    "VarianceScalingResult",
    "VolatilitySignatureAnalyzer",
    "VolatilitySignatureResult",
    "extract_daily_bar",
]

