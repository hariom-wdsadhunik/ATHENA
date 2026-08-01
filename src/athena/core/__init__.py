"""Core package for ATHENA v2 (Level 0 Infrastructure).

Provides base exceptions, type definitions, constants, interfaces, registry,
monadic Result, structured logging, event bus, and metadata tracking.
"""

from athena.core import (
    constants,
    events,
    exceptions,
    interfaces,
    logging,
    metadata,
    registry,
    result,
    types,
)
from athena.core.constants import (
    DEFAULT_BENCHMARK_SHARPE,
    DEFAULT_CONFIDENCE_LEVEL,
    DEFAULT_RANDOM_SEED,
    EPSILON,
    MIN_STATISTICAL_SAMPLES,
)
from athena.core.events import Event, EventBus, default_event_bus
from athena.core.exceptions import (
    AthenaEngineError,
    AthenaError,
    ConfigurationError,
    DataError,
    FeatureError,
    SimulationError,
    StrategyError,
    ValidationError,
)
from athena.core.interfaces import ComponentInterface, LifecycleInterface, SerializableInterface
from athena.core.logging import configure_logging, get_logger
from athena.core.metadata import ExecutionMetadata, compute_sha256_dict, compute_sha256_file
from athena.core.registry import Registry
from athena.core.result import Err, Ok, Result
from athena.core.types import (
    BarField,
    ExecutionType,
    FeatureName,
    Symbol,
    TimeFrame,
    Timestamp,
    TradeSide,
)

__all__ = [
    "BarField",
    "ComponentInterface",
    "DEFAULT_BENCHMARK_SHARPE",
    "DEFAULT_CONFIDENCE_LEVEL",
    "DEFAULT_RANDOM_SEED",
    "EPSILON",
    "Err",
    "Event",
    "EventBus",
    "ExecutionMetadata",
    "ExecutionType",
    "FeatureName",
    "LifecycleInterface",
    "MIN_STATISTICAL_SAMPLES",
    "Ok",
    "Registry",
    "Result",
    "SerializableInterface",
    "Symbol",
    "TimeFrame",
    "Timestamp",
    "TradeSide",
    "AthenaEngineError",
    "AthenaError",
    "ConfigurationError",
    "DataError",
    "FeatureError",
    "SimulationError",
    "StrategyError",
    "ValidationError",
    "compute_sha256_dict",
    "compute_sha256_file",
    "configure_logging",
    "constants",
    "default_event_bus",
    "events",
    "exceptions",
    "get_logger",
    "interfaces",
    "logging",
    "metadata",
    "registry",
    "result",
    "types",
]

