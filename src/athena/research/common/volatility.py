"""Causal Pre-Sample Volatility Infrastructure for ATHENA Research Programs.

Provides strictly causal Lag-1 Average True Range (ATR) calculation with
pre-sample lead-in warm-up, ensuring that macro volatility regime classifications
never rely on contemporaneous Day-0 information.
"""

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from athena.research.common.exceptions import InsufficientPreSampleError

CALCULATION_VERSION: str = "1.1.0"
CANONICAL_MINIMUM_WARMUP_DAYS: int = 14


@dataclass(frozen=True)
class PreSampleWindowConfig:
    """Configuration contract for causal pre-sample warm-up window.

    Scientific Contract:
    - min_warmup_days = 14 (canonical non-negotiable minimum)
    - warmup_days_required = 14 by default (configurable, e.g. 28)
    - 28 days is an optional engineering target to reduce initial-state influence,
      not a mandatory research standard unless explicitly chosen by ResearchSpecification.
    - fail-closed behavior is mandatory; no runtime safety bypass is exposed.
    """

    warmup_days_required: int = 14
    atr_period: int = 14
    min_warmup_days: int = CANONICAL_MINIMUM_WARMUP_DAYS

    def __post_init__(self) -> None:
        if self.min_warmup_days < CANONICAL_MINIMUM_WARMUP_DAYS:
            raise ValueError(
                f"min_warmup_days cannot be less than canonical minimum "
                f"({CANONICAL_MINIMUM_WARMUP_DAYS}), got {self.min_warmup_days}"
            )
        if self.warmup_days_required < self.min_warmup_days:
            raise ValueError(
                f"warmup_days_required ({self.warmup_days_required}) cannot be less than "
                f"min_warmup_days ({self.min_warmup_days})"
            )
        if self.atr_period != 14:
            raise ValueError(f"Canonical ATR period must be 14, got {self.atr_period}")


@dataclass(frozen=True)
class DailyBar:
    """Normalized representation of a single trading day's extremum prices."""

    trading_date: date
    high_price: float
    low_price: float
    close_price: float

    def __post_init__(self) -> None:
        if self.high_price < self.low_price:
            raise ValueError(
                f"high_price ({self.high_price}) cannot be less than low_price ({self.low_price}) "
                f"for trading date {self.trading_date}"
            )
        if self.high_price <= 0.0 or self.low_price <= 0.0 or self.close_price <= 0.0:
            raise ValueError(
                f"Prices must be strictly positive, got high={self.high_price}, "
                f"low={self.low_price}, close={self.close_price} for {self.trading_date}"
            )


class CausalATRProvenance(BaseModel):
    """Cryptographic and operational provenance metadata for causal ATR calculation."""

    model_config = ConfigDict(frozen=True)

    dataset_id: str = Field(description="Origin dataset identifier")
    symbol: str = Field(description="Financial instrument symbol")
    timeframe: str = Field(description="Bar timeframe resolution")
    warmup_days_required: int = Field(ge=CANONICAL_MINIMUM_WARMUP_DAYS, description="Required pre-sample days")
    warmup_days_available: int = Field(ge=0, description="Available pre-sample days in source data")
    warmup_trading_days_consumed: int = Field(ge=0, description="Actual pre-sample trading days used")
    study_start_date: str = Field(description="First evaluated study day (ISO date)")
    study_end_date: str = Field(description="Last evaluated study day (ISO date)")
    study_trading_days_evaluated: int = Field(ge=0, description="Total study days evaluated")
    atr_period: int = Field(default=14, description="ATR period parameter")
    calculation_version: str = Field(default=CALCULATION_VERSION, description="Calculator engine version")
    provenance_hash: str = Field(description="SHA-256 fingerprint of calculation parameters and outputs")

    def to_dict(self) -> dict[str, Any]:
        """Serialize provenance to a standard dictionary."""
        return self.model_dump()


def extract_daily_bar(item: Any) -> DailyBar | None:
    """Extract a verified DailyBar from various research domain representations.

    Supports:
    - DailyBar instances
    - R001 TradingDayBlock (requires present asian, london, and new_york sessions)
    - Duck-typed objects with trading_date, high_price/high, low_price/low, close_price/close
    - Mapping/dict with equivalent keys

    Returns None if the item is invalid, incomplete, or fails completeness checks.
    """
    if isinstance(item, DailyBar):
        return item

    # Support R001 TradingDayBlock
    if hasattr(item, "trading_date") and hasattr(item, "asian") and hasattr(item, "london") and hasattr(item, "new_york"):
        asian = item.asian
        london = item.london
        ny = item.new_york
        if asian is None or london is None or ny is None:
            return None
        if not getattr(asian, "is_present", True) or not getattr(london, "is_present", True) or not getattr(ny, "is_present", True):
            return None
        try:
            high_val = max(float(asian.high_price), float(london.high_price), float(ny.high_price))
            low_val = min(float(asian.low_price), float(london.low_price), float(ny.low_price))
            close_val = float(ny.close_price)
            t_date = item.trading_date
            return DailyBar(trading_date=t_date, high_price=high_val, low_price=low_val, close_price=close_val)
        except (AttributeError, TypeError, ValueError):
            return None

    # Support dictionary
    if isinstance(item, dict):
        try:
            t_date = item.get("trading_date") or item["date"]
            raw_h = item.get("high_price")
            if raw_h is None:
                raw_h = item.get("high")
            if raw_h is None:
                return None

            raw_l = item.get("low_price")
            if raw_l is None:
                raw_l = item.get("low")
            if raw_l is None:
                return None

            raw_c = item.get("close_price")
            if raw_c is None:
                raw_c = item.get("close")
            if raw_c is None:
                return None

            high_val = float(raw_h)
            low_val = float(raw_l)
            close_val = float(raw_c)
            return DailyBar(trading_date=t_date, high_price=high_val, low_price=low_val, close_price=close_val)
        except (KeyError, TypeError, ValueError):
            return None

    # Support duck-typed object
    if hasattr(item, "trading_date"):
        try:
            t_date = item.trading_date
            raw_h = getattr(item, "high_price", None)
            if raw_h is None:
                raw_h = getattr(item, "high", None)
            if raw_h is None:
                return None

            raw_l = getattr(item, "low_price", None)
            if raw_l is None:
                raw_l = getattr(item, "low", None)
            if raw_l is None:
                return None

            raw_c = getattr(item, "close_price", None)
            if raw_c is None:
                raw_c = getattr(item, "close", None)
            if raw_c is None:
                return None

            high_val = float(raw_h)
            low_val = float(raw_l)
            close_val = float(raw_c)
            return DailyBar(trading_date=t_date, high_price=high_val, low_price=low_val, close_price=close_val)
        except (AttributeError, TypeError, ValueError):
            return None

    return None


class CausalATRCalculator:
    """Strictly causal Lag-1 Average True Range calculator with pre-sample warm-up.

    Enforces:
    1. Pre-sample historical depth >= config.warmup_days_required.
    2. Strict fail-closed semantics (raises InsufficientPreSampleError).
    3. Exact output contract:
       output[i] = ATR_14 available at the beginning of study day i.
       Therefore: output[i] in F_(i-1).
       No contemporaneous session information from study day i enters output[i].
    4. True Range:
       TR_t = max(H_t - L_t, |H_t - C_(t-1)|, |L_t - C_(t-1)|)
       where C_(t-1) is the verified preceding trading day's New York close.
    5. Weekend handling: Monday uses Friday's preceding NY close without fabricating weekend bars.
    6. Warm-up days are never emitted as study observations.
    """

    def __init__(self, config: PreSampleWindowConfig | None = None) -> None:
        self.config = config or PreSampleWindowConfig()
        self._last_provenance: CausalATRProvenance | None = None

    @property
    def last_provenance(self) -> CausalATRProvenance | None:
        """Return provenance metadata from the most recent calculation, if any."""
        return self._last_provenance

    def compute_causal_lag1_atr(
        self,
        warmup_days: Sequence[Any],
        study_days: Sequence[Any],
        dataset_id: str = "UNKNOWN",
        symbol: str = "UNKNOWN",
        timeframe: str = "1m",
    ) -> np.ndarray:
        """Compute strictly causal Lag-1 ATR vector for study_days.

        Args:
            warmup_days: Pre-sample trading day domain objects (ordered chronologically).
            study_days: Study trading day domain objects to evaluate (ordered chronologically).
            dataset_id: Identifier of the source dataset for provenance.
            symbol: Instrument symbol.
            timeframe: Discretization timeframe.

        Returns:
            np.ndarray of shape (len(study_days),) where index i corresponds to the
            Lag-1 ATR available at the beginning of study day i.

        Raises:
            InsufficientPreSampleError: If valid pre-sample days < config.warmup_days_required.
            ValueError: If days are not strictly chronologically sorted.
        """
        atr_array, provenance = self.compute_causal_lag1_atr_with_provenance(
            warmup_days=warmup_days,
            study_days=study_days,
            dataset_id=dataset_id,
            symbol=symbol,
            timeframe=timeframe,
        )
        self._last_provenance = provenance
        return atr_array

    def compute_causal_lag1_atr_with_provenance(
        self,
        warmup_days: Sequence[Any],
        study_days: Sequence[Any],
        dataset_id: str = "UNKNOWN",
        symbol: str = "UNKNOWN",
        timeframe: str = "1m",
    ) -> tuple[np.ndarray, CausalATRProvenance]:
        """Compute strictly causal Lag-1 ATR vector along with verified provenance metadata."""
        # 1. Parse and extract valid DailyBars from warmup_days
        extracted_warmup: list[DailyBar] = []
        for item in warmup_days:
            bar = extract_daily_bar(item)
            if bar is not None:
                extracted_warmup.append(bar)

        # 2. Enforce strict fail-closed contract on pre-sample depth
        available_warmup_count = len(extracted_warmup)
        if available_warmup_count < self.config.warmup_days_required:
            raise InsufficientPreSampleError(
                symbol=symbol,
                available_days=available_warmup_count,
                required_days=self.config.warmup_days_required,
            )

        # 3. Parse and extract valid DailyBars from study_days
        extracted_study: list[DailyBar] = []
        for item in study_days:
            bar = extract_daily_bar(item)
            if bar is not None:
                extracted_study.append(bar)

        n_study = len(extracted_study)
        if n_study == 0:
            empty_res = np.empty(0, dtype=np.float64)
            prov = CausalATRProvenance(
                dataset_id=dataset_id,
                symbol=symbol,
                timeframe=timeframe,
                warmup_days_required=self.config.warmup_days_required,
                warmup_days_available=available_warmup_count,
                warmup_trading_days_consumed=available_warmup_count,
                study_start_date="NONE",
                study_end_date="NONE",
                study_trading_days_evaluated=0,
                atr_period=self.config.atr_period,
                calculation_version=CALCULATION_VERSION,
                provenance_hash=hashlib.sha256(b"empty").hexdigest(),
            )
            self._last_provenance = prov
            return empty_res, prov

        # 4. Concatenate warmup and study into continuous chronological sequence
        combined: list[DailyBar] = extracted_warmup + extracted_study
        total_days = len(combined)

        # Verify strict chronological ordering
        for idx in range(1, total_days):
            prev_date = combined[idx - 1].trading_date
            curr_date = combined[idx].trading_date
            if curr_date <= prev_date:
                raise ValueError(
                    f"Trading days must be strictly sorted chronologically: "
                    f"day[{idx - 1}]={prev_date} >= day[{idx}]={curr_date}"
                )

        # 5. Compute True Ranges across the combined sequence
        # Index 0 (earliest pre-sample bar) has no prior close in window; uses H - L
        true_ranges = np.zeros(total_days, dtype=np.float64)
        true_ranges[0] = combined[0].high_price - combined[0].low_price

        for idx in range(1, total_days):
            high_val = combined[idx].high_price
            low_val = combined[idx].low_price
            prev_c = combined[idx - 1].close_price
            true_ranges[idx] = max(high_val - low_val, abs(high_val - prev_c), abs(low_val - prev_c))

        # 6. Initialize initial ATR state from the first atr_period True Ranges of the warm-up window
        period = self.config.atr_period
        curr_atr = float(np.mean(true_ranges[:period]))

        # 7. Apply Wilder's recursive smoothing across the remainder of the pre-sample window
        k_warmup = available_warmup_count
        for idx in range(period, k_warmup):
            curr_atr = (curr_atr * (period - 1) + true_ranges[idx]) / float(period)

        # At this point, curr_atr is ATR_{14, -1}, evaluated strictly through day -1
        # It is available at the start of study day 0 (zero contemporaneous leakage)

        # 8. Emit Lag-1 ATR for each study day, updating the state causally after emission
        output = np.zeros(n_study, dtype=np.float64)

        for s_idx in range(n_study):
            # Record Lag-1 ATR available BEFORE study day s_idx begins
            output[s_idx] = curr_atr

            # Update state with study day s_idx's True Range for subsequent days
            comb_idx = k_warmup + s_idx
            curr_atr = (curr_atr * (period - 1) + true_ranges[comb_idx]) / float(period)

        # 9. Compute cryptographic provenance hash
        study_start = str(extracted_study[0].trading_date)
        study_end = str(extracted_study[-1].trading_date)
        hash_payload = {
            "dataset_id": dataset_id,
            "symbol": symbol,
            "timeframe": timeframe,
            "warmup_days_required": self.config.warmup_days_required,
            "warmup_days_available": available_warmup_count,
            "warmup_trading_days_consumed": k_warmup,
            "study_start_date": study_start,
            "study_end_date": study_end,
            "study_trading_days_evaluated": n_study,
            "atr_period": period,
            "first_emitted_atr": float(output[0]),
            "last_emitted_atr": float(output[-1]),
            "calculation_version": CALCULATION_VERSION,
        }
        prov_hash = hashlib.sha256(json.dumps(hash_payload, sort_keys=True).encode("utf-8")).hexdigest()

        provenance = CausalATRProvenance(
            dataset_id=dataset_id,
            symbol=symbol,
            timeframe=timeframe,
            warmup_days_required=self.config.warmup_days_required,
            warmup_days_available=available_warmup_count,
            warmup_trading_days_consumed=k_warmup,
            study_start_date=study_start,
            study_end_date=study_end,
            study_trading_days_evaluated=n_study,
            atr_period=period,
            calculation_version=CALCULATION_VERSION,
            provenance_hash=prov_hash,
        )
        self._last_provenance = provenance
        return output, provenance
