"""Feature Engine package for ATHENA v2."""

from athena.features.base import AbstractFeatureTransformer, FeatureMatrix
from athena.features.pipeline import FeaturePipeline
from athena.features.transformers import (
    FEATURE_TRANSFORMER_REGISTRY,
    ATRFeatureTransformer,
    FractionalDiffTransformer,
    RollingVolatilityTransformer,
    RollingZScoreTransformer,
    RSIFeatureTransformer,
    WilliamsFractalTransformer,
)

# Convenient aliases for architectural backward compatibility
RSITransformer = RSIFeatureTransformer
ATRTransformer = ATRFeatureTransformer

__all__ = [
    "ATRFeatureTransformer",
    "ATRTransformer",
    "AbstractFeatureTransformer",
    "FEATURE_TRANSFORMER_REGISTRY",
    "FeatureMatrix",
    "FeaturePipeline",
    "FractionalDiffTransformer",
    "RSIFeatureTransformer",
    "RSITransformer",
    "RollingVolatilityTransformer",
    "RollingZScoreTransformer",
    "WilliamsFractalTransformer",
]
