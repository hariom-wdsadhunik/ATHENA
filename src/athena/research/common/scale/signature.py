"""Volatility Signature Plot data generation and multi-scale spectrum analysis.

Computes realized variance and bipower variation across a geometric or arbitrary
spectrum of sampling intervals Delta t, diagnosing market microstructure noise
and diffusion characteristics across scales.
"""

import hashlib
import json
from collections.abc import Sequence

from athena.research.common.exceptions import (
    InsufficientObservationsError,
    UnsupportedScaleError,
)
from athena.research.common.scale.estimators import ScaleEstimator
from athena.research.common.scale.models import (
    AnnualizationConfig,
    ScaleBar,
    ScaleDefinition,
    ScaleEstimatorResult,
    VolatilitySignatureResult,
)


class VolatilitySignatureAnalyzer:
    """Orchestrates deterministic multi-scale volatility signature analysis."""

    def __init__(
        self,
        scales_minutes: Sequence[int] = (1, 2, 5, 10, 15, 30, 60),
        base_timeframe_minutes: int = 1,
        subsample_averaging: bool = False,
        separate_sessions: bool = True,
        annualization_config: AnnualizationConfig | None = None,
    ) -> None:
        if not scales_minutes:
            raise ValueError("scales_minutes cannot be empty")

        # Validate strictly positive and ascending
        sorted_scales = sorted(scales_minutes)
        if any(s < 1 for s in sorted_scales):
            raise ValueError(f"All scales must be >= 1 minute, got {scales_minutes}")

        self.scales_minutes = list(scales_minutes)
        self.base_timeframe_minutes = base_timeframe_minutes
        self.subsample_averaging = subsample_averaging
        self.separate_sessions = separate_sessions
        self.annualization_config = annualization_config

    def compute_signature(
        self,
        bars: Sequence[ScaleBar],
        symbol: str = "UNKNOWN",
        base_timeframe: str = "1m",
    ) -> VolatilitySignatureResult:
        """Compute volatility signature curve across configured scales.

        Args:
            bars: Chronological sequence of validated ScaleBar instances.
            symbol: Asset symbol string.
            base_timeframe: Timeframe identifier of input bars.

        Returns:
            VolatilitySignatureResult containing the multi-scale curve and noise diagnostics.
        """
        if not bars:
            raise InsufficientObservationsError("Zero bars provided for signature analysis.")

        curve: list[ScaleEstimatorResult] = []

        for scale in self.scales_minutes:
            if scale < self.base_timeframe_minutes or scale % self.base_timeframe_minutes != 0:
                raise UnsupportedScaleError(
                    f"Requested scale {scale}m is incompatible with base timeframe "
                    f"{self.base_timeframe_minutes}m"
                )

            estimator = ScaleEstimator(
                scale_minutes=scale,
                scale_definition=ScaleDefinition.SAMPLING_INTERVAL,
                base_timeframe_minutes=self.base_timeframe_minutes,
                subsample_averaging=self.subsample_averaging,
                separate_sessions=self.separate_sessions,
                annualization_config=self.annualization_config,
            )
            result = estimator.estimate(bars=bars, symbol=symbol, base_timeframe=base_timeframe)
            curve.append(result)

        # Estimate microstructure noise variance:
        # sigma_eps^2 = max(0, (RV_min - RV_coarse) / (2 * N_min))
        noise_estimate: float | None = None
        if len(curve) >= 2:
            min_result = curve[0]
            coarse_result = curve[-1]
            n_min = min_result.valid_return_count
            if n_min > 0:
                rv_diff = min_result.realized_variance - coarse_result.realized_variance
                noise_estimate = max(0.0, float(rv_diff / (2.0 * n_min)))

        # Provenance hash for the entire curve
        identity_payload = {
            "symbol": symbol,
            "base_timeframe": base_timeframe,
            "scales_minutes": self.scales_minutes,
            "subsample_averaging": self.subsample_averaging,
            "point_hashes": [pt.provenance.provenance_hash for pt in curve],
        }
        prov_json = json.dumps(identity_payload, sort_keys=True)
        prov_hash = hashlib.sha256(prov_json.encode("utf-8")).hexdigest()

        return VolatilitySignatureResult(
            symbol=symbol,
            base_timeframe=base_timeframe,
            scales_minutes=self.scales_minutes,
            curve=curve,
            microstructure_noise_estimate=noise_estimate,
            provenance_hash=prov_hash,
        )
