"""Pure mathematical estimators for Realized Variance, Realized Volatility, and Bipower Variation.

Implements:
1. Realized Variance (RV = sum(r_k^2))
2. Realized Volatility (RVOL = sqrt(RV))
3. Bipower Variation (BV = (pi/2) * (N / (N - 1)) * sum(|r_k| * |r_{k-1}|))
4. Comprehensive ScaleEstimator orchestrator with complete cryptographic provenance.
"""

import hashlib
import math
from collections.abc import Sequence

import numpy as np

from athena.research.common.exceptions import (
    InsufficientObservationsError,
)
from athena.research.common.scale.models import (
    AnnualizationConfig,
    ScaleBar,
    ScaleDefinition,
    ScaleEstimatorResult,
    ScaleProvenance,
)
from athena.research.common.scale.subsampler import (
    aggregate_bars,
    extract_intraday_returns,
    generate_shifted_subsamples,
    validate_chronological_bars,
)

ESTIMATOR_VERSION: str = "1.0.0"
MU1_SQUARED_INV: float = math.pi / 2.0  # (sqrt(2/pi))^-2 = pi/2 ~ 1.5707963267948966
NUMERICAL_TOLERANCE: float = 1e-15


class RealizedVarianceEstimator:
    """Pure mathematical calculator for Realized Variance and Realized Volatility."""

    @staticmethod
    def calculate(returns: np.ndarray | Sequence[float]) -> tuple[float, float]:
        """Compute Realized Variance (RV) and Realized Volatility (RVOL).

        Formula:
            RV = sum_{k=1}^N (r_k^2)
            RVOL = sqrt(RV)

        Scientific Contract:
        - Strict float64 precision.
        - Validate all return entries are finite.
        - RV cannot be negative. Infinitesimal negative values within tolerance (1e-15)
          are clamped to 0.0 after verification; larger negatives raise ValueError.
        - RVOL is raw unannualized standard deviation of price path.

        Args:
            returns: Sequence or 1D array of log returns r_k.

        Returns:
            tuple of (realized_variance, realized_volatility).

        Raises:
            InsufficientObservationsError: If returns sequence has fewer than 1 observation.
            ValueError: If non-finite values are encountered or negative variance exceeds tolerance.
        """
        arr = np.asarray(returns, dtype=np.float64)
        if arr.ndim != 1 or arr.size < 1:
            raise InsufficientObservationsError(
                f"Realized variance requires at least 1 return observation, got {arr.size}"
            )

        if not np.all(np.isfinite(arr)):
            raise ValueError("Return series contains non-finite values (NaN or Inf)")

        # Sum of squared returns using pairwise summation for float64 accuracy
        squared = np.square(arr)
        rv = float(math.fsum(squared.tolist()))

        if rv < 0.0:
            if rv >= -NUMERICAL_TOLERANCE:
                rv = 0.0
            else:
                raise ValueError(f"Realized variance calculation yielded invalid negative value: {rv}")

        rvol = math.sqrt(rv)
        return (rv, rvol)


class BipowerVariationEstimator:
    """Jump-robust continuous variation estimator via Barndorff-Nielsen & Shephard (2004).

    Formula:
        BV = (pi / 2) * (N / (N - 1)) * sum_{k=2}^N (|r_k| * |r_{k-1}|)

    Statistical Qualification:
    Bipower variation is a jump-robust diagnostic for integrated variance under
    Brownian semimartingale plus finite-activity jump assumptions. It does not
    claim to perfectly eliminate jumps in arbitrary non-semimartingale processes.
    """

    @staticmethod
    def calculate(returns: np.ndarray | Sequence[float]) -> float:
        """Compute finite-sample corrected Bipower Variation.

        Args:
            returns: Sequence or 1D array of log returns r_k.

        Returns:
            bipower_variation: Float >= 0.0.

        Raises:
            InsufficientObservationsError: If returns sequence has fewer than 2 observations.
            ValueError: If non-finite values are encountered or negative variation exceeds tolerance.
        """
        arr = np.asarray(returns, dtype=np.float64)
        if arr.ndim != 1 or arr.size < 2:
            raise InsufficientObservationsError(
                f"Bipower variation requires at least 2 return observations, got {arr.size}"
            )

        if not np.all(np.isfinite(arr)):
            raise ValueError("Return series contains non-finite values (NaN or Inf)")

        n = arr.size
        abs_r = np.abs(arr)
        adjacent_products = abs_r[1:] * abs_r[:-1]
        raw_sum = float(math.fsum(adjacent_products.tolist()))

        # Finite-sample correction factor: N / (N - 1)
        finite_correction = float(n) / float(n - 1)
        bv = MU1_SQUARED_INV * finite_correction * raw_sum

        if bv < 0.0:
            if bv >= -NUMERICAL_TOLERANCE:
                bv = 0.0
            else:
                raise ValueError(f"Bipower variation calculation yielded invalid negative value: {bv}")

        return bv


class ScaleEstimator:
    """High-level scale-dependent volatility estimator orchestrator."""

    def __init__(
        self,
        scale_minutes: int,
        scale_definition: ScaleDefinition = ScaleDefinition.SAMPLING_INTERVAL,
        base_timeframe_minutes: int = 1,
        subsample_averaging: bool = False,
        separate_sessions: bool = True,
        annualization_config: AnnualizationConfig | None = None,
    ) -> None:
        if scale_minutes < base_timeframe_minutes:
            raise ValueError(
                f"Scale minutes ({scale_minutes}) cannot be smaller than base timeframe "
                f"({base_timeframe_minutes})"
            )
        self.scale_minutes = scale_minutes
        self.scale_definition = scale_definition
        self.base_timeframe_minutes = base_timeframe_minutes
        self.subsample_averaging = subsample_averaging
        self.separate_sessions = separate_sessions
        self.annualization_config = annualization_config

    def estimate(
        self,
        bars: Sequence[ScaleBar],
        symbol: str = "UNKNOWN",
        base_timeframe: str = "1m",
    ) -> ScaleEstimatorResult:
        """Execute scale-dependent volatility estimation over provided bars.

        Args:
            bars: Chronological sequence of validated ScaleBar instances.
            symbol: Financial asset ticker string.
            base_timeframe: Base timeframe string identifier (e.g. "1m").

        Returns:
            ScaleEstimatorResult containing RV, RVOL, BV, JV, and complete provenance.
        """
        validate_chronological_bars(bars)

        if not bars:
            raise InsufficientObservationsError("Zero bars provided for scale estimation.")

        # Aggregate bars if target scale is coarser and subsample averaging is disabled
        target_bars: Sequence[ScaleBar]
        if self.scale_minutes > self.base_timeframe_minutes and not self.subsample_averaging:
            target_bars = aggregate_bars(
                bars=bars,
                target_scale_minutes=self.scale_minutes,
                base_timeframe_minutes=self.base_timeframe_minutes,
            )
        else:
            target_bars = bars

        # Extract returns
        intraday_r, intersession_r, missing_count = extract_intraday_returns(
            bars=target_bars,
            scale_minutes=self.scale_minutes,
            separate_sessions=self.separate_sessions,
        )

        # Handle subsample averaging across shifted grids if configured
        rv: float
        rvol: float
        bv: float | None = None

        if self.subsample_averaging and self.scale_minutes > self.base_timeframe_minutes:
            k = self.scale_minutes // self.base_timeframe_minutes
            shifted_grids = generate_shifted_subsamples(bars, k)
            rv_list: list[float] = []
            bv_list: list[float] = []

            for grid in shifted_grids:
                g_intra, _, _ = extract_intraday_returns(
                    bars=grid,
                    scale_minutes=self.scale_minutes,
                    separate_sessions=self.separate_sessions,
                )
                if len(g_intra) >= 1:
                    g_rv, _ = RealizedVarianceEstimator.calculate(g_intra)
                    rv_list.append(g_rv)
                if len(g_intra) >= 2:
                    g_bv = BipowerVariationEstimator.calculate(g_intra)
                    bv_list.append(g_bv)

            if not rv_list:
                raise InsufficientObservationsError(
                    f"Zero valid returns across all shifted grids at scale {self.scale_minutes}m."
                )

            rv = float(math.fsum(rv_list) / len(rv_list))
            rvol = math.sqrt(rv)
            if bv_list:
                bv = float(math.fsum(bv_list) / len(bv_list))
        else:
            if len(intraday_r) < 1:
                raise InsufficientObservationsError(
                    f"Insufficient intrasession returns ({len(intraday_r)}) for scale {self.scale_minutes}m."
                )
            rv, rvol = RealizedVarianceEstimator.calculate(intraday_r)
            if len(intraday_r) >= 2:
                bv = BipowerVariationEstimator.calculate(intraday_r)

        # Jump variation
        jump_var: float | None = None
        if bv is not None:
            jump_var = max(0.0, rv - bv)

        # Intersession variance
        intersession_var = 0.0
        if len(intersession_r) > 0:
            intersession_var, _ = RealizedVarianceEstimator.calculate(intersession_r)

        # Optional annualization
        ann_rvol: float | None = None
        if self.annualization_config and self.annualization_config.enabled:
            ann_rvol = rvol * self.annualization_config.factor()

        # Input fingerprint
        fp_payload = f"{symbol}|{len(bars)}|{bars[0].timestamp.isoformat()}|{bars[-1].timestamp.isoformat()}|{bars[0].open}|{bars[-1].close}"
        input_fingerprint = hashlib.sha256(fp_payload.encode("utf-8")).hexdigest()

        # Build provenance
        provenance = ScaleProvenance.create(
            estimator_name=self.__class__.__name__,
            estimator_version=ESTIMATOR_VERSION,
            symbol=symbol,
            base_timeframe=base_timeframe,
            scale_definition=self.scale_definition,
            scale_minutes=self.scale_minutes,
            total_observations=len(target_bars),
            valid_returns=len(intraday_r),
            missing_returns=missing_count,
            input_fingerprint=input_fingerprint,
            window_start=bars[0].timestamp,
            window_end=bars[-1].timestamp,
            annualization_config=self.annualization_config,
        )

        return ScaleEstimatorResult(
            scale_definition=self.scale_definition,
            scale_minutes=self.scale_minutes,
            realized_variance=rv,
            realized_volatility=rvol,
            bipower_variation=bv,
            jump_variation=jump_var,
            annualized_realized_volatility=ann_rvol,
            observation_count=len(target_bars),
            valid_return_count=len(intraday_r),
            missing_return_count=missing_count,
            intersession_return_count=len(intersession_r),
            intersession_variance=intersession_var,
            provenance=provenance,
        )
