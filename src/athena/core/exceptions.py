"""Root exception hierarchy and module-specific exception classes for ATHENA v2.

Every exception raised within ATHENA v2 inherits from AthenaError, ensuring strongly typed
error propagation and diagnostic tracing across pipeline boundaries.
"""

from typing import Any


class AthenaError(Exception):
    """Root base exception for all ATHENA v2 system errors.

    Args:
        message: Human-readable error diagnostic message.
        context: Optional dictionary containing contextual metadata (e.g., run_id, symbol).
    """

    def __init__(self, message: str, context: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.context = context or {}

    def __str__(self) -> str:
        if self.context:
            context_str = ", ".join(f"{k}={v!r}" for k, v in sorted(self.context.items()))
            return f"{self.message} [{context_str}]"
        return self.message


# =============================================================================
# Level 1: Configuration Exceptions
# =============================================================================


class ConfigurationError(AthenaError):
    """Base exception for configuration parsing and validation errors."""


class ConfigNotFoundError(ConfigurationError):
    """Raised when a specified YAML or JSON configuration file cannot be found."""


class ConfigValidationError(ConfigurationError):
    """Raised when configuration parameters fail Pydantic or schema validation."""


# =============================================================================
# Level 2: Data Exceptions
# =============================================================================


class DataError(AthenaError):
    """Base exception for data loader, cleaner, and schema errors."""


class DataIngestionError(DataError):
    """Raised when raw data file reading or ingestion fails."""


class SchemaMismatchError(DataError):
    """Raised when ingested data fails structural column or type schema validation."""


class DataCleaningError(DataError):
    """Raised when time-series data cleaning or imputation fails safety checks."""


class DateRangeBoundsError(DataError):
    """Raised when requested date boundaries contain no overlapping records."""


class DatasetUnavailableError(DataError):
    """Raised when a requested dataset is missing, unavailable, invalid, or deferred from research."""


# =============================================================================
# Level 3: Feature Exceptions
# =============================================================================


class FeatureError(AthenaError):
    """Base exception for feature transformation and pipeline errors."""


class LookAheadLeakageError(FeatureError):
    """Raised when a feature transformer accesses future data indices (t + k)."""


class FeatureCalculationError(FeatureError):
    """Raised when mathematical transformation yields unexpected NaN or infinity."""


# =============================================================================
# Level 4: Strategy Exceptions
# =============================================================================


class StrategyError(AthenaError):
    """Base exception for strategy SDK and alpha generation errors."""


class StrategyExecutionError(StrategyError):
    """Raised when strategy signal logic violates position bounds or raises internal errors."""


# =============================================================================
# Level 5: Simulation Exceptions
# =============================================================================


class SimulationError(AthenaError):
    """Base exception for backtest simulation engine errors."""


class ExecutionDragError(SimulationError):
    """Raised when market drag (slippage/fee) models fail numerical limits."""


# =============================================================================
# Level 6: Validation Exceptions
# =============================================================================


class ValidationError(AthenaError):
    """Base exception for statistical hypothesis validation errors."""


class ValidationEngineError(ValidationError):
    """Raised when validation engine calculation or fold evaluation fails."""


class StatisticalValidationError(ValidationError):
    """Alias for statistical hypothesis validation errors."""


class InsufficientDataError(ValidationError):
    """Raised when return series is too short for higher-moment statistical tests."""


# =============================================================================
# Level 6.5: Optimization Exceptions
# =============================================================================


class OptimizationError(AthenaError):
    """Base exception for hyperparameter optimization engine errors."""


AthenaOptimizationError = OptimizationError


# =============================================================================
# Level 7: Storage & Reporting Exceptions
# =============================================================================


class StorageError(AthenaError):
    """Base exception for artifact persistence and repository errors."""


class ArtifactChecksumError(StorageError):
    """Raised when stored artifact SHA-256 hash fails integrity verification."""


class ReportingError(AthenaError):
    """Base exception for diagnostic tearsheet rendering errors."""


# =============================================================================
# Level 8: Core Engine Exceptions
# =============================================================================


class EngineError(AthenaError):
    """Base exception for top-level pipeline runner and orchestrator errors."""


AthenaEngineError = EngineError
