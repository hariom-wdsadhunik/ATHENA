"""Feature Engine package for ATHENA v2.

Provides Level 3 feature transformation abstractions, zero look-ahead bias audit pipelines,
and standard quantitative feature transformers.
"""

from athena.features.base import AbstractFeatureTransformer, FeatureMatrix
from athena.features.pipeline import FeaturePipeline
from athena.features.transformers import (
    ATRFeatureTransformer,
    FractionalDiffTransformer,
    RSIFeatureTransformer,
    RollingVolatilityTransformer,
    RollingZScoreTransformer,
)

__all__ = [
    "ATRFeatureTransformer",
    "AbstractFeatureTransformer",
    "FeatureMatrix",
    "FeaturePipeline",
    "FractionalDiffTransformer",
    "RSIFeatureTransformer",
    "RollingVolatilityTransformer",
    "RollingZScoreTransformer",
]
