"""Dataset Validation Report Models for ATHENA.

Stores granular violation records and aggregate validation summary reports.
"""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class ValidationSeverity(StrEnum):
    """Validation rule violation severity levels."""

    CRITICAL = "CRITICAL"
    WARNING = "WARNING"
    INFO = "INFO"


class ValidationViolation(BaseModel):
    """Granular violation detail record."""

    rule_id: str
    rule_name: str
    severity: ValidationSeverity
    message: str
    row_index: int | None = None
    timestamp_utc: str | None = None
    column: str | None = None
    observed_value: Any = None
    expected_condition: str | None = None


class DatasetValidationReport(BaseModel):
    """Comprehensive validation execution audit report."""

    dataset_symbol: str
    timeframe: str
    total_rows: int
    validation_timestamp_utc: str
    is_valid: bool
    critical_violations_count: int
    warning_violations_count: int
    info_violations_count: int
    missing_candles_count: int
    duplicate_candles_count: int
    invalid_ohlc_count: int
    violations: list[ValidationViolation] = Field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialize validation report summary to dictionary."""
        return {
            "dataset_symbol": self.dataset_symbol,
            "timeframe": self.timeframe,
            "total_rows": self.total_rows,
            "validation_timestamp_utc": self.validation_timestamp_utc,
            "is_valid": self.is_valid,
            "critical_violations_count": self.critical_violations_count,
            "warning_violations_count": self.warning_violations_count,
            "info_violations_count": self.info_violations_count,
            "missing_candles_count": self.missing_candles_count,
            "duplicate_candles_count": self.duplicate_candles_count,
            "invalid_ohlc_count": self.invalid_ohlc_count,
            "total_violations_count": len(self.violations),
        }
