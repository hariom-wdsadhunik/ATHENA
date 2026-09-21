"""Variance scaling diagnostics and multi-horizon variance ratio infrastructure.

Provides:
1. Multi-horizon variance ratio diagnostic VR(q) = Var(r_q) / (q * Var(r_1)).
2. Empirical scaling exponent alpha estimated via OLS regression: ln Var(r_q) = beta_0 + alpha * ln q.
3. Implied Hurst exponent H = alpha / 2 under fractional Brownian motion assumptions.

Statistical Qualification:
The scaling exponent alpha and implied Hurst exponent H are purely descriptive
statistical diagnostics of return variance scaling across aggregation horizons q.
Values of H > 0.5 (super-diffusion) or H < 0.5 (sub-diffusion) indicate empirical
deviations from standard Brownian motion (e.g., serial autocorrelation or heavy tails),
and must NOT be interpreted as causal proof of directional momentum or mean-reversion.
"""

import hashlib
import json
import math
from collections.abc import Sequence

import numpy as np

from athena.research.common.exceptions import InsufficientObservationsError
from athena.research.common.scale.models import (
    ScaleBar,
    VarianceScalingResult,
)
from athena.research.common.scale.subsampler import extract_intraday_returns

MIN_RETURNS_REQUIRED: int = 30
MIN_HORIZONS_REQUIRED: int = 3


class VarianceScalingEstimator:
    """Estimates variance scaling behavior and multi-horizon variance ratios."""

    def __init__(
        self,
        horizons: Sequence[int] = (1, 2, 4, 8, 16, 32),
        base_scale_minutes: int = 1,
        separate_sessions: bool = True,
    ) -> None:
        if len(horizons) < MIN_HORIZONS_REQUIRED:
            raise ValueError(
                f"Variance scaling requires at least {MIN_HORIZONS_REQUIRED} horizons, got {len(horizons)}"
            )
        if any(q < 1 for q in horizons):
            raise ValueError(f"All horizons must be >= 1, got {horizons}")

        self.horizons = sorted(set(horizons))
        if 1 not in self.horizons:
            self.horizons.insert(0, 1)

        self.base_scale_minutes = base_scale_minutes
        self.separate_sessions = separate_sessions

    def estimate_from_returns(
        self,
        returns: np.ndarray | Sequence[float],
        symbol: str = "UNKNOWN",
    ) -> VarianceScalingResult:
        """Estimate variance ratios and scaling exponent from a contiguous return series.

        Args:
            returns: 1D array or sequence of base 1-period log returns.
            symbol: Financial asset symbol string.

        Returns:
            VarianceScalingResult containing variance ratios, alpha, H, and R^2.

        Raises:
            InsufficientObservationsError: If returns count is below MIN_RETURNS_REQUIRED (30).
            ValueError: If non-finite values are present or variance is non-positive.
        """
        arr = np.asarray(returns, dtype=np.float64)
        if arr.ndim != 1 or arr.size < MIN_RETURNS_REQUIRED:
            raise InsufficientObservationsError(
                f"Variance scaling regression requires at least {MIN_RETURNS_REQUIRED} valid returns, "
                f"got {arr.size}"
            )

        if not np.all(np.isfinite(arr)):
            raise ValueError("Returns contain non-finite values (NaN or Inf)")

        # Base variance at q=1
        base_var = float(np.var(arr, ddof=1))
        if base_var <= 0.0 or not math.isfinite(base_var):
            raise ValueError(f"Base return variance must be strictly positive, got {base_var}")

        variance_ratios: dict[int, float] = {}
        log_q_list: list[float] = []
        log_var_list: list[float] = []

        for q in self.horizons:
            if q == 1:
                variance_ratios[1] = 1.0
                log_q_list.append(math.log(1.0))
                log_var_list.append(math.log(base_var))
                continue

            # Non-overlapping aggregated returns of length q
            usable_len = (arr.size // q) * q
            if usable_len < q * 2:
                # Horizon too large for available sample size; stop collecting
                continue

            reshaped = arr[:usable_len].reshape(-1, q)
            q_returns = np.sum(reshaped, axis=1)

            if q_returns.size < 2:
                continue

            q_var = float(np.var(q_returns, ddof=1))
            if q_var <= 0.0 or not math.isfinite(q_var):
                continue

            vr = float(q_var / (float(q) * base_var))
            variance_ratios[q] = vr
            log_q_list.append(math.log(float(q)))
            log_var_list.append(math.log(q_var))

        if len(log_q_list) < MIN_HORIZONS_REQUIRED:
            raise InsufficientObservationsError(
                f"Insufficient valid aggregated horizons ({len(log_q_list)}) for OLS scaling regression. "
                f"Minimum required is {MIN_HORIZONS_REQUIRED}."
            )

        # OLS regression: ln Var(r_q) = beta_0 + alpha * ln q
        x = np.array(log_q_list, dtype=np.float64)
        y = np.array(log_var_list, dtype=np.float64)

        # Centered OLS slope alpha = Cov(x, y) / Var(x)
        x_mean = float(np.mean(x))
        y_mean = float(np.mean(y))
        ss_xx = float(np.sum((x - x_mean) ** 2))
        ss_xy = float(np.sum((x - x_mean) * (y - y_mean)))
        ss_yy = float(np.sum((y - y_mean) ** 2))

        if ss_xx <= 1e-12:
            raise ValueError("Collinear horizon grid; regression variance undefined.")

        alpha = float(ss_xy / ss_xx)
        implied_hurst = float(alpha / 2.0)

        # Coefficient of determination R^2
        r_squared = float((ss_xy ** 2) / (ss_xx * ss_yy)) if ss_yy > 1e-12 else 1.0
        r_squared = min(1.0, max(0.0, r_squared))

        # Provenance hash
        prov_dict = {
            "symbol": symbol,
            "base_scale_minutes": self.base_scale_minutes,
            "horizons": list(variance_ratios.keys()),
            "variance_ratios": {str(k): round(v, 8) for k, v in variance_ratios.items()},
            "scaling_exponent": round(alpha, 8),
            "implied_hurst": round(implied_hurst, 8),
            "observation_count": arr.size,
        }
        prov_json = json.dumps(prov_dict, sort_keys=True)
        prov_hash = hashlib.sha256(prov_json.encode("utf-8")).hexdigest()

        interp_note = (
            "Diagnostic variance scaling exponent alpha = 2H. Under pure Brownian motion, "
            "alpha = 1.0 (H = 0.5). Alpha > 1.0 or Alpha < 1.0 represents empirical scaling "
            "deviation (sub/super-diffusion or autocorrelation), not a causal proof of momentum "
            "or mean-reversion."
        )

        return VarianceScalingResult(
            symbol=symbol,
            base_scale_minutes=self.base_scale_minutes,
            horizons=list(variance_ratios.keys()),
            variance_ratios=variance_ratios,
            scaling_exponent=alpha,
            implied_hurst_exponent=implied_hurst,
            r_squared=r_squared,
            observation_count=arr.size,
            interpretation_note=interp_note,
            provenance_hash=prov_hash,
        )

    def estimate_from_bars(
        self,
        bars: Sequence[ScaleBar],
        symbol: str = "UNKNOWN",
    ) -> VarianceScalingResult:
        """Extract intrasession returns from bars and compute variance scaling."""
        intraday_r, _, _ = extract_intraday_returns(
            bars=bars,
            scale_minutes=self.base_scale_minutes,
            separate_sessions=self.separate_sessions,
        )
        return self.estimate_from_returns(returns=intraday_r, symbol=symbol)
