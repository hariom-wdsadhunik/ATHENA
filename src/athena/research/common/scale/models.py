"""Data models, scale definitions, and provenance structures for scale-dependent volatility.

Enforces strict separation of scale concepts:
- SAMPLING INTERVAL (Delta t): distance between observations used for returns.
- AGGREGATION HORIZON (tau): time span represented by an aggregated return.
- ROLLING WINDOW: number/time span of observations used by an estimator.

All models are frozen, immutable, and fail-closed under Pydantic v2.
"""

import hashlib
import json
import math
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from athena.research.common.exceptions import InvalidPriceError


class ScaleDefinition(StrEnum):
    """Explicit distinction of temporal scale semantics."""

    SAMPLING_INTERVAL = "sampling_interval"
    AGGREGATION_HORIZON = "aggregation_horizon"
    ROLLING_WINDOW = "rolling_window"


class ScaleBar(BaseModel):
    """Normalized representation of a single intraday price bar with strict invariant checks."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0

    @model_validator(mode="after")
    def validate_bar_invariants(self) -> "ScaleBar":
        # Check finite values
        for name, val in [
            ("open", self.open),
            ("high", self.high),
            ("low", self.low),
            ("close", self.close),
            ("volume", self.volume),
        ]:
            if not math.isfinite(val):
                raise InvalidPriceError(f"Non-finite value for '{name}': {val}")

        # Check positive prices
        if self.open <= 0.0 or self.high <= 0.0 or self.low <= 0.0 or self.close <= 0.0:
            raise InvalidPriceError(
                f"Prices must be strictly positive: open={self.open}, high={self.high}, "
                f"low={self.low}, close={self.close}"
            )

        if self.volume < 0.0:
            raise InvalidPriceError(f"Volume must be non-negative: volume={self.volume}")

        # Extremum boundaries with 1e-9 tolerance for 64-bit float precision
        tol = 1e-9
        if self.high < self.low - tol:
            raise InvalidPriceError(f"High ({self.high}) cannot be less than low ({self.low})")
        if self.high < max(self.open, self.close) - tol:
            raise InvalidPriceError(
                f"High ({self.high}) cannot be less than max(open={self.open}, close={self.close})"
            )
        if self.low > min(self.open, self.close) + tol:
            raise InvalidPriceError(
                f"Low ({self.low}) cannot be greater than min(open={self.open}, close={self.close})"
            )

        # UTC timestamp normalization check
        if self.timestamp.tzinfo is None:
            # If naive, treat as UTC or require explicit UTC
            object.__setattr__(self, "timestamp", self.timestamp.replace(tzinfo=UTC))

        return self


class AnnualizationConfig(BaseModel):
    """Explicit, provenance-tracked annualization configuration."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    enabled: bool = False
    trading_days_per_year: float = Field(default=252.0, gt=0.0)
    session_hours_per_day: float = Field(default=24.0, gt=0.0, le=24.0)

    def factor(self) -> float:
        """Compute square-root annualization factor for standard deviation (RVOL)."""
        return math.sqrt(self.trading_days_per_year * (24.0 / self.session_hours_per_day))


class ScaleProvenance(BaseModel):
    """Cryptographic provenance record for a scale-dependent calculation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    estimator_name: str
    estimator_version: str
    symbol: str
    base_timeframe: str
    scale_definition: ScaleDefinition
    scale_minutes: int
    window_start: datetime | None = None
    window_end: datetime | None = None
    total_observations: int
    valid_returns: int
    missing_returns: int
    completeness_ratio: float
    annualization_config: AnnualizationConfig | None = None
    input_fingerprint: str
    provenance_hash: str

    @classmethod
    def create(
        cls,
        estimator_name: str,
        estimator_version: str,
        symbol: str,
        base_timeframe: str,
        scale_definition: ScaleDefinition,
        scale_minutes: int,
        total_observations: int,
        valid_returns: int,
        missing_returns: int,
        input_fingerprint: str,
        window_start: datetime | None = None,
        window_end: datetime | None = None,
        annualization_config: AnnualizationConfig | None = None,
    ) -> "ScaleProvenance":
        completeness = (
            float(valid_returns) / float(total_observations - 1)
            if total_observations > 1
            else 1.0
        )
        completeness = min(1.0, max(0.0, completeness))

        # Scientific identity payload (strictly deterministic, zero wall-clock noise)
        identity_dict = {
            "estimator_name": estimator_name,
            "estimator_version": estimator_version,
            "symbol": symbol,
            "base_timeframe": base_timeframe,
            "scale_definition": scale_definition.value,
            "scale_minutes": scale_minutes,
            "total_observations": total_observations,
            "valid_returns": valid_returns,
            "missing_returns": missing_returns,
            "input_fingerprint": input_fingerprint,
            "annualization_enabled": annualization_config.enabled if annualization_config else False,
        }
        canonical_json = json.dumps(identity_dict, sort_keys=True)
        prov_hash = hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()

        return cls(
            estimator_name=estimator_name,
            estimator_version=estimator_version,
            symbol=symbol,
            base_timeframe=base_timeframe,
            scale_definition=scale_definition,
            scale_minutes=scale_minutes,
            window_start=window_start,
            window_end=window_end,
            total_observations=total_observations,
            valid_returns=valid_returns,
            missing_returns=missing_returns,
            completeness_ratio=completeness,
            annualization_config=annualization_config,
            input_fingerprint=input_fingerprint,
            provenance_hash=prov_hash,
        )


class ScaleEstimatorResult(BaseModel):
    """Immutable result container for scale-dependent volatility estimation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    scale_definition: ScaleDefinition
    scale_minutes: int
    realized_variance: float = Field(ge=0.0)
    realized_volatility: float = Field(ge=0.0)
    bipower_variation: float | None = Field(default=None, ge=0.0)
    jump_variation: float | None = Field(default=None, ge=0.0)
    annualized_realized_volatility: float | None = Field(default=None, ge=0.0)
    observation_count: int = Field(ge=0)
    valid_return_count: int = Field(ge=0)
    missing_return_count: int = Field(ge=0)
    intersession_return_count: int = Field(default=0, ge=0)
    intersession_variance: float = Field(default=0.0, ge=0.0)
    provenance: ScaleProvenance


class VolatilitySignatureResult(BaseModel):
    """Deterministic volatility signature spectrum across multiple sampling intervals."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    symbol: str
    base_timeframe: str
    scales_minutes: list[int]
    curve: list[ScaleEstimatorResult]
    microstructure_noise_estimate: float | None = Field(default=None, ge=0.0)
    provenance_hash: str


class VarianceScalingResult(BaseModel):
    """Diagnostic variance scaling and multi-horizon variance ratio result."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    symbol: str
    base_scale_minutes: int
    horizons: list[int]
    variance_ratios: dict[int, float]
    scaling_exponent: float  # alpha = 2H
    implied_hurst_exponent: float  # H = alpha / 2
    r_squared: float
    observation_count: int
    interpretation_note: str
    provenance_hash: str
