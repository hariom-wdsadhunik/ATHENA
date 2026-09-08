"""Domain Models for ATHENA R001 — Market Session Structure Research Program.

Provides strongly typed immutable Pydantic models and exceptions for dataset references,
session observations, session windows, and trading-day block representations.
"""

from datetime import date, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class R001Error(Exception):
    """Base exception for all R001 research program errors."""

    def __init__(self, message: str, context: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.context = context or {}


class R001DataValidationError(R001Error):
    """Raised when an R001 dataset contract check fails."""


class R001SessionBuilderError(R001Error):
    """Raised when UTC session partitioning or block building encounters invalid state."""


class SessionType(StrEnum):
    """Supported market session types for R001 research."""

    ASIAN = "Asian"
    LONDON = "London"
    NEW_YORK = "New York"


class DatasetReference(BaseModel):
    """Immutable reference contract establishing verified dataset identity and fingerprint."""

    model_config = ConfigDict(frozen=True)

    dataset_id: str = Field(min_length=1, description="Sequential dataset identifier (e.g. DS_000001)")
    symbol: str = Field(min_length=1, description="Market symbol (e.g. EURUSD, XAUUSD)")
    timeframe: str = Field(min_length=1, description="Timeframe resolution (e.g. 1m)")
    sha256: str = Field(min_length=64, max_length=64, description="Cryptographic SHA-256 fingerprint")
    rows: int = Field(ge=0, description="Total number of market rows")
    start_timestamp: str = Field(min_length=1, description="ISO-8601 UTC start timestamp")
    end_timestamp: str = Field(min_length=1, description="ISO-8601 UTC end timestamp")

    def to_dict(self) -> dict[str, Any]:
        """Serialize dataset reference to dictionary."""
        return self.model_dump()


class SessionWindow(BaseModel):
    """Immutable representation of a session time window and summary metrics."""

    model_config = ConfigDict(frozen=True)

    session_type: SessionType = Field(description="Session classification")
    start_time: datetime = Field(description="UTC session start timestamp")
    end_time: datetime = Field(description="UTC session end timestamp")
    bars_count: int = Field(ge=0, description="Number of M1 bars inside window")
    open_price: float = Field(description="Session opening price")
    high_price: float = Field(description="Session highest price")
    low_price: float = Field(description="Session lowest price")
    close_price: float = Field(description="Session closing price")


class SessionObservation(BaseModel):
    """Canonical data model for a single session observation within a trading day."""

    model_config = ConfigDict(frozen=True)

    trading_date: date = Field(description="UTC calendar trading date")
    session_type: SessionType = Field(description="Session classification")
    dataset_id: str = Field(min_length=1, description="Origin dataset identifier")
    symbol: str = Field(min_length=1, description="Market symbol")
    timeframe: str = Field(min_length=1, description="Timeframe resolution")
    bars_count: int = Field(ge=0, description="Number of M1 bars inside session")
    start_time: datetime = Field(description="UTC start timestamp")
    end_time: datetime = Field(description="UTC end timestamp")
    open_price: float = Field(description="Session opening price")
    high_price: float = Field(description="Session highest price")
    low_price: float = Field(description="Session lowest price")
    close_price: float = Field(description="Session closing price")


class TradingDayBlock(BaseModel):
    """Immutable representation of a full UTC calendar trading day D_i.

    Contains matched Asian, London, and New York session observations.
    Preserves intra-day session dependency without substituting missing data.
    """

    model_config = ConfigDict(frozen=True)

    trading_date: date = Field(description="UTC calendar date for trading day D_i")
    asian: SessionObservation | None = Field(default=None, description="Asian session observation")
    london: SessionObservation | None = Field(default=None, description="London session observation")
    new_york: SessionObservation | None = Field(default=None, description="New York session observation")

    @property
    def is_complete(self) -> bool:
        """Return True if all 3 sessions exist and each has >= 400 M1 bars."""
        return (
            self.asian is not None
            and self.asian.bars_count >= 400
            and self.london is not None
            and self.london.bars_count >= 400
            and self.new_york is not None
            and self.new_york.bars_count >= 400
        )

    @property
    def is_partial(self) -> bool:
        """Return True if at least one session exists, but day is not complete."""
        has_any = (
            self.asian is not None
            or self.london is not None
            or self.new_york is not None
        )
        return has_any and not self.is_complete

    @property
    def is_missing(self) -> bool:
        """Return True if no sessions exist for this date."""
        return (
            self.asian is None
            and self.london is None
            and self.new_york is None
        )
