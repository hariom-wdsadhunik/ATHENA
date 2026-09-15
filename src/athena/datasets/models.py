"""Dataset Domain Models for ATHENA v3 Dataset Management Platform.

Provides immutable Pydantic models for DatasetMetadata and DatasetValidationResult.
"""

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DatasetAvailabilityStatus(str, Enum):
    """Authoritative dataset corpus availability state."""

    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    MISSING = "MISSING"
    INVALID = "INVALID"
    CORRUPT = "CORRUPT"
    DEFERRED = "DEFERRED"


class DatasetValidationResult(BaseModel):
    """Immutable validation result reporting dataset data quality metrics."""

    model_config = ConfigDict(frozen=True)

    duplicate_rows: int = Field(ge=0, description="Count of duplicate timestamp rows")
    missing_rows: int = Field(ge=0, description="Count of missing timestamp step gaps")
    invalid_ohlc: int = Field(ge=0, description="Count of invalid OHLC boundary violations")
    unordered_rows: int = Field(ge=0, description="Count of non-monotonic timestamp rows")
    missing_values: int = Field(ge=0, description="Count of NaN/null value cells")
    warnings: list[str] = Field(default_factory=list, description="List of validation warning messages")
    errors: list[str] = Field(default_factory=list, description="List of validation error messages")
    health_score: float = Field(ge=0.0, le=100.0, description="Deterministic overall dataset health score (0-100)")

    def to_dict(self) -> dict[str, Any]:
        """Convert validation result to dictionary."""
        return self.model_dump()


class DatasetMetadata(BaseModel):
    """Immutable dataset metadata container describing imported dataset provenance."""

    model_config = ConfigDict(frozen=True)

    dataset_id: str = Field(pattern=r"^DS_\d{6}$", description="Unique sequential dataset identifier (e.g. DS_000001)")
    dataset_name: str = Field(min_length=1, description="Human-readable dataset name")
    asset_class: str = Field(min_length=1, description="Asset class (forex, metals, crypto, indices)")
    symbol: str = Field(min_length=1, description="Market symbol (e.g. EURUSD, XAUUSD)")
    timeframe: str = Field(min_length=1, description="Timeframe resolution (e.g. 5m, 1h, 1d)")
    broker: str = Field(default="MetaTrader 5", description="Broker or data vendor name")
    timezone: str = Field(default="UTC", description="Data timezone standard")
    source_file: str = Field(min_length=1, description="Relative or absolute path to raw source CSV file")
    parquet_file: str = Field(min_length=1, description="Relative path to converted Parquet file")
    sha256: str = Field(min_length=64, max_length=64, description="SHA-256 cryptographic fingerprint of raw source file")
    rows: int = Field(ge=0, description="Total number of market rows")
    columns: list[str] = Field(default_factory=list, description="List of column names in schema")
    start_timestamp: str = Field(min_length=1, description="ISO-8601 UTC timestamp of first candle")
    end_timestamp: str = Field(min_length=1, description="ISO-8601 UTC timestamp of last candle")
    imported_at: str = Field(min_length=1, description="ISO-8601 UTC timestamp of dataset import")
    validation_score: float = Field(ge=0.0, le=100.0, description="Dataset health validation score (0-100)")
    tags: list[str] = Field(default_factory=list, description="Categorical metadata tags")
    notes: str = Field(default="", description="Additional researcher notes")
    status: DatasetAvailabilityStatus = Field(default=DatasetAvailabilityStatus.AVAILABLE, description="Corpus availability status")
    research_eligible: bool = Field(default=True, description="Whether dataset is eligible for research")

    def to_dict(self) -> dict[str, Any]:
        """Convert metadata to dictionary."""
        return self.model_dump()


class CorpusCellStatus(BaseModel):
    """Immutable status entry for a specific Symbol x Timeframe cell in the target research corpus."""

    model_config = ConfigDict(frozen=True)

    symbol: str = Field(min_length=1, description="Market symbol (e.g. EURUSD, XAUUSD)")
    timeframe: str = Field(min_length=1, description="Timeframe resolution (e.g. 1m, 5m, 15m, 1h, 4h, 1d)")
    asset_class: str = Field(min_length=1, description="Asset class (forex, metals, crypto, indices)")
    status: DatasetAvailabilityStatus = Field(description="Corpus availability status")
    reason: str | None = Field(default=None, description="Diagnostic explanation if unavailable, invalid, or deferred")
    research_eligible: bool = Field(description="Scientific eligibility for quantitative research campaigns")
    ingestion_eligible: bool = Field(default=True, description="Eligibility for automated or manual MT5 ingestion")
    dataset_id: str | None = Field(default=None, description="Canonical registered dataset ID if available (e.g. DS_000001)")
    source_file: str | None = Field(default=None, description="Relative path to raw source CSV file if present")
    parquet_file: str | None = Field(default=None, description="Relative path to Parquet file if present")
    sha256: str | None = Field(default=None, description="Cryptographic SHA-256 fingerprint if present")
    rows: int = Field(default=0, ge=0, description="Total market rows (0 if unavailable)")
    validation_score: float | None = Field(default=None, ge=0.0, le=100.0, description="Validation health score (0-100)")

    def to_dict(self) -> dict[str, Any]:
        """Convert corpus cell status to dictionary."""
        return self.model_dump()


class CorpusManifest(BaseModel):
    """Authoritative container tracking all 24 target Symbol x Timeframe research combinations."""

    model_config = ConfigDict(frozen=True)

    version: str = Field(default="1.0", description="Corpus manifest schema version")
    target_symbols: list[str] = Field(default_factory=lambda: ["XAUUSD", "EURUSD", "GBPUSD", "USDJPY"])
    target_timeframes: list[str] = Field(default_factory=lambda: ["1m", "5m", "15m", "1h", "4h", "1d"])
    total_intended: int = Field(default=24, description="Total target combinations in research matrix")
    available_count: int = Field(description="Count of verified available datasets")
    unavailable_count: int = Field(description="Count of currently unavailable combinations")
    invalid_count: int = Field(default=0, description="Count of invalid/corrupt datasets")
    deferred_count: int = Field(default=0, description="Count of deferred datasets")
    research_eligible_count: int = Field(description="Count of datasets eligible for research execution")
    cells: list[CorpusCellStatus] = Field(description="Complete list of 24 matrix cells")

    def to_dict(self) -> dict[str, Any]:
        """Convert corpus manifest to dictionary."""
        return self.model_dump()
