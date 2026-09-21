"""Scale-dependent volatility estimation and multi-scale diagnostic infrastructure.

Provides:
- Realized Variance (RV)
- Realized Volatility (RVOL)
- Bipower Variation (BV)
- Volatility Signature Spectrum
- Variance Scaling Exponent and Multi-Horizon Variance Ratios
- Cryptographic SHA-256 Provenance Records
"""

from athena.research.common.scale.estimators import (
    ESTIMATOR_VERSION,
    BipowerVariationEstimator,
    RealizedVarianceEstimator,
    ScaleEstimator,
)
from athena.research.common.scale.models import (
    AnnualizationConfig,
    ScaleBar,
    ScaleDefinition,
    ScaleEstimatorResult,
    ScaleProvenance,
    VarianceScalingResult,
    VolatilitySignatureResult,
)
from athena.research.common.scale.scaling import (
    MIN_HORIZONS_REQUIRED,
    MIN_RETURNS_REQUIRED,
    VarianceScalingEstimator,
)
from athena.research.common.scale.signature import (
    VolatilitySignatureAnalyzer,
)
from athena.research.common.scale.subsampler import (
    aggregate_bars,
    extract_intraday_returns,
    generate_shifted_subsamples,
    validate_chronological_bars,
)

__all__ = [
    "AnnualizationConfig",
    "BipowerVariationEstimator",
    "ESTIMATOR_VERSION",
    "MIN_HORIZONS_REQUIRED",
    "MIN_RETURNS_REQUIRED",
    "RealizedVarianceEstimator",
    "ScaleBar",
    "ScaleDefinition",
    "ScaleEstimator",
    "ScaleEstimatorResult",
    "ScaleProvenance",
    "VarianceScalingEstimator",
    "VarianceScalingResult",
    "VolatilitySignatureAnalyzer",
    "VolatilitySignatureResult",
    "aggregate_bars",
    "extract_intraday_returns",
    "generate_shifted_subsamples",
    "validate_chronological_bars",
]
