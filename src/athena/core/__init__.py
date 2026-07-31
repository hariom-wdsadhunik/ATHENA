"""Core package for ATHENA v2.

Provides Level 0 infrastructure (exceptions, types, constants, interfaces, registry, result, logging, events, metadata)
and Level 8 PipelineRunner orchestration engine.
"""

from athena.core import constants, events, exceptions, interfaces, logging, metadata, registry, result, types
from athena.core.constants import DEFAULT_BENCHMARK_SHARPE, DEFAULT_CONFIDENCE_LEVEL, DEFAULT_RANDOM_SEED, EPSILON, MIN_STATISTICAL_SAMPLES
from athena.core.events import Event, EventBus
from athena.core.exceptions import AthenaError, AthenaEngineError, ConfigurationError, DataError, FeatureError, SimulationError, StrategyError, ValidationError
from athena.core.interfaces import ComponentInterface, LifecycleInterface, SerializableInterface
from athena.core.logging import configure_logging, get_logger
from athena.core.metadata import ExecutionMetadata, compute_sha256_dict
from athena.core.registry import Registry
from athena.core.result import Err, Ok, Result
from athena.core.runner import PipelineRunner
from athena.core.types import BarField, ExecutionType, FeatureName, Symbol, TimeFrame, Timestamp, TradeSide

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
    "PipelineRunner",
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
    "configure_logging",
    "constants",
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
