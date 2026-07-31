"""Unit tests for ATHENA v2 core infrastructure (exceptions and types)."""

from datetime import datetime, timezone

import pytest

from athena.core.exceptions import (
    ArtifactChecksumError,
    AthenaError,
    ConfigNotFoundError,
    ConfigValidationError,
    ConfigurationError,
    DataCleaningError,
    DataError,
    DataIngestionError,
    DateRangeBoundsError,
    EngineError,
    ExecutionDragError,
    FeatureCalculationError,
    FeatureError,
    InsufficientDataError,
    LookAheadLeakageError,
    ReportingError,
    SchemaMismatchError,
    SimulationError,
    StorageError,
    StrategyError,
    StrategyExecutionError,
    ValidationError,
)
from athena.core.types import BarField, ExecutionType, TimeFrame, TradeSide


class TestAthenaExceptions:
    """Test suite for exception hierarchy and formatting."""

    def test_base_athena_error_formatting_without_context(self) -> None:
        """Verify AthenaError string formatting without context metadata."""
        err = AthenaError("Base system error occurred")
        assert str(err) == "Base system error occurred"
        assert err.message == "Base system error occurred"
        assert err.context == {}

    def test_base_athena_error_formatting_with_context(self) -> None:
        """Verify AthenaError string formatting with sorted context metadata."""
        err = AthenaError("Data ingestion failed", context={"symbol": "BTC-USDT", "rows": 0})
        assert str(err) == "Data ingestion failed [rows=0, symbol='BTC-USDT']"
        assert err.context["symbol"] == "BTC-USDT"

    def test_exception_inheritance_hierarchy(self) -> None:
        """Verify that all specific exceptions inherit from their respective base classes and AthenaError."""
        # Level 1
        assert issubclass(ConfigNotFoundError, ConfigurationError)
        assert issubclass(ConfigValidationError, ConfigurationError)
        assert issubclass(ConfigurationError, AthenaError)

        # Level 2
        assert issubclass(DataIngestionError, DataError)
        assert issubclass(SchemaMismatchError, DataError)
        assert issubclass(DataCleaningError, DataError)
        assert issubclass(DateRangeBoundsError, DataError)
        assert issubclass(DataError, AthenaError)

        # Level 3
        assert issubclass(LookAheadLeakageError, FeatureError)
        assert issubclass(FeatureCalculationError, FeatureError)
        assert issubclass(FeatureError, AthenaError)

        # Level 4
        assert issubclass(StrategyExecutionError, StrategyError)
        assert issubclass(StrategyError, AthenaError)

        # Level 5
        assert issubclass(ExecutionDragError, SimulationError)
        assert issubclass(SimulationError, AthenaError)

        # Level 6
        assert issubclass(InsufficientDataError, ValidationError)
        assert issubclass(ValidationError, AthenaError)

        # Level 7
        assert issubclass(ArtifactChecksumError, StorageError)
        assert issubclass(StorageError, AthenaError)
        assert issubclass(ReportingError, AthenaError)

        # Level 8
        assert issubclass(EngineError, AthenaError)

    def test_raising_and_catching_derived_exceptions(self) -> None:
        """Verify derived exceptions can be caught as AthenaError."""
        with pytest.raises(AthenaError) as exc_info:
            raise LookAheadLeakageError("Feature accessed index t+1", context={"feature": "rsi_14"})

        captured = exc_info.value
        assert isinstance(captured, LookAheadLeakageError)
        assert isinstance(captured, FeatureError)
        assert "t+1" in str(captured)


class TestAthenaTypes:
    """Test suite for primitive types and enumerations."""

    def test_timeframe_enum_values(self) -> None:
        """Verify TimeFrame string enum values."""
        assert TimeFrame.TICK.value == "tick"
        assert TimeFrame.MINUTE_1.value == "1m"
        assert TimeFrame.MINUTE_5.value == "5m"
        assert TimeFrame.HOUR_1.value == "1h"
        assert TimeFrame.DAY_1.value == "1d"

    def test_bar_field_enum_values(self) -> None:
        """Verify BarField standard column identifiers."""
        assert BarField.TIMESTAMP.value == "timestamp"
        assert BarField.OPEN.value == "open"
        assert BarField.CLOSE.value == "close"

    def test_trade_side_and_execution_type_enums(self) -> None:
        """Verify TradeSide and ExecutionType enum values."""
        assert TradeSide.BUY.value == "BUY"
        assert TradeSide.SELL.value == "SELL"
        assert ExecutionType.MARKET.value == "MARKET"
        assert ExecutionType.LIMIT.value == "LIMIT"
