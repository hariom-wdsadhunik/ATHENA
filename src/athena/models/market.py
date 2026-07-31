"""Market domain models for ATHENA v2.

Defines immutable Pydantic models for Candles (OHLCV), Datasets, Orders, Trades, and Positions.
"""

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from athena.core.types import ExecutionType, Symbol, TimeFrame, TradeSide


class Candle(BaseModel):
    """Immutable single OHLCV price bar domain model."""

    model_config = ConfigDict(frozen=True)

    timestamp: datetime = Field(..., description="Bar start timestamp (UTC).")
    symbol: Symbol = Field(..., description="Asset ticker symbol.")
    open: float = Field(..., gt=0.0, description="Opening price.")
    high: float = Field(..., gt=0.0, description="Highest price.")
    low: float = Field(..., gt=0.0, description="Lowest price.")
    close: float = Field(..., gt=0.0, description="Closing price.")
    volume: float = Field(..., ge=0.0, description="Traded base asset volume.")

    @model_validator(mode="after")
    def validate_price_bounds(self) -> "Candle":
        """Enforce high >= max(open, close) and low <= min(open, close)."""
        if self.high < max(self.open, self.close):
            raise ValueError(f"High price {self.high} must be >= max(open={self.open}, close={self.close})")
        if self.low > min(self.open, self.close):
            raise ValueError(f"Low price {self.low} must be <= min(open={self.open}, close={self.close})")
        return self

    def to_dict(self) -> dict[str, Any]:
        """Serialize candle to dictionary."""
        return self.model_dump(mode="json")


class Dataset(BaseModel):
    """Immutable market dataset metadata domain model."""

    model_config = ConfigDict(frozen=True)

    dataset_id: str = Field(..., description="Unique dataset identifier.")
    symbol: Symbol = Field(..., description="Asset ticker symbol.")
    timeframe: TimeFrame = Field(..., description="Time-series bar timeframe.")
    start_date: datetime = Field(..., description="UTC start timestamp.")
    end_date: datetime = Field(..., description="UTC end timestamp.")
    row_count: int = Field(..., ge=0, description="Total number of bars.")
    sha256_hash: str = Field(..., description="Cryptographic SHA-256 hash of dataset content.")

    @model_validator(mode="after")
    def validate_date_bounds(self) -> "Dataset":
        """Enforce start_date <= end_date."""
        if self.start_date > self.end_date:
            raise ValueError(f"start_date {self.start_date} cannot be after end_date {self.end_date}")
        return self

    def to_dict(self) -> dict[str, Any]:
        """Serialize dataset metadata to dictionary."""
        return self.model_dump(mode="json")


class Order(BaseModel):
    """Immutable backtest order request domain model."""

    model_config = ConfigDict(frozen=True)

    order_id: str = Field(..., description="Unique order identifier.")
    timestamp: datetime = Field(..., description="Order creation timestamp (UTC).")
    symbol: Symbol = Field(..., description="Asset ticker symbol.")
    side: TradeSide = Field(..., description="Order direction (BUY/SELL).")
    execution_type: ExecutionType = Field(default=ExecutionType.MARKET, description="Execution type.")
    quantity: float = Field(..., gt=0.0, description="Base asset order quantity.")
    limit_price: float | None = Field(default=None, description="Optional limit price.")

    def to_dict(self) -> dict[str, Any]:
        """Serialize order to dictionary."""
        return self.model_dump(mode="json")


class Trade(BaseModel):
    """Immutable executed trade transaction domain model."""

    model_config = ConfigDict(frozen=True)

    trade_id: str = Field(..., description="Unique trade transaction identifier.")
    order_id: str = Field(..., description="Associated order identifier.")
    timestamp: datetime = Field(..., description="Execution timestamp (UTC).")
    symbol: Symbol = Field(..., description="Asset ticker symbol.")
    side: TradeSide = Field(..., description="Executed side (BUY/SELL).")
    price: float = Field(..., gt=0.0, description="Executed price.")
    quantity: float = Field(..., gt=0.0, description="Executed base asset quantity.")
    fee: float = Field(default=0.0, ge=0.0, description="Exchange fee in quote currency.")
    slippage: float = Field(default=0.0, ge=0.0, description="Execution slippage in price units.")

    def to_dict(self) -> dict[str, Any]:
        """Serialize trade to dictionary."""
        return self.model_dump(mode="json")


class Position(BaseModel):
    """Immutable portfolio position exposure state domain model."""

    model_config = ConfigDict(frozen=True)

    symbol: Symbol = Field(..., description="Asset ticker symbol.")
    quantity: float = Field(..., description="Base asset position quantity (positive for long, negative for short).")
    average_entry_price: float = Field(..., ge=0.0, description="Volume-weighted average entry price.")
    current_price: float = Field(..., gt=0.0, description="Current market price.")
    unrealized_pnl: float = Field(..., description="Unrealized profit/loss.")
    realized_pnl: float = Field(default=0.0, description="Realized profit/loss.")

    def to_dict(self) -> dict[str, Any]:
        """Serialize position to dictionary."""
        return self.model_dump(mode="json")
