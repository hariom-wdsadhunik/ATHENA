"""System-wide immutable constants for ATHENA v2.

Defines mathematical precision thresholds, default statistical confidence gates,
and system boundaries.
"""

from typing import Final

# System Version & Environment Constants
DEFAULT_TIMEZONE: Final[str] = "UTC"
DEFAULT_ENCODING: Final[str] = "utf-8"

# Numerical Precision & Mathematical Stability
EPSILON: Final[float] = 1e-12
MAX_MATRIX_CONDITION_NUMBER: Final[float] = 1e10
DEFAULT_FLOAT_PRECISION: Final[str] = "float64"

# Statistical Confidence & Validation Constants
DEFAULT_CONFIDENCE_LEVEL: Final[float] = 0.95
DEFAULT_BENCHMARK_SHARPE: Final[float] = 0.0
MIN_STATISTICAL_SAMPLES: Final[int] = 30
DEFAULT_BOOTSTRAP_ITERATIONS: Final[int] = 1000

# Default Seed & Determinism
DEFAULT_RANDOM_SEED: Final[int] = 42

# Performance & SLA Bounds
MAX_MEMORY_FACTOR: Final[float] = 2.0
MAX_FEATURE_PROCESSING_TIME_SEC: Final[float] = 2.0
MAX_SIMULATION_TIME_SEC: Final[float] = 0.5
