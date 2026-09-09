"""Trading-Day Block BCa Bootstrap Engine for ATHENA R001.

Provides true Bias-Corrected and Accelerated (BCa) bootstrap confidence interval estimation
operating strictly on whole trading-day block units D_i to preserve intra-day session dependencies.
"""

from collections.abc import Callable

import numpy as np
from scipy.stats import norm

from athena.research.r001.models import BCaResult


class TradingDayBlockBootstrap:
    """Trading-day block BCa bootstrap engine."""

    @classmethod
    def compute_bca_ci(
        cls,
        data: np.ndarray,
        statistic_fn: Callable[[np.ndarray], float],
        iterations: int = 2000,
        random_seed: int = 42,
        confidence: float = 0.95,
    ) -> BCaResult:
        """Compute true BCa 95% confidence interval for a statistic function on trading-day blocks.

        Args:
            data: Input 1D or 2D array where axis 0 represents trading-day blocks D_i.
            statistic_fn: Callable mapping data array to a scalar float statistic.
            iterations: Number of bootstrap iterations (default 2000).
            random_seed: RNG seed for deterministic reproduction (default 42).
            confidence: Target confidence level (default 0.95).

        Returns:
            BCaResult containing lower/upper CI bounds, bias z0, acceleration a, and status.
        """
        if iterations < 50:
            return BCaResult(
                status="UNAVAILABLE",
                message=f"Bootstrap iteration count ({iterations}) below minimum required (50).",
            )
        if not (0.50 < confidence < 1.0):
            return BCaResult(
                status="UNAVAILABLE",
                message=f"Invalid confidence level ({confidence}). Must be between 0.50 and 1.0.",
            )

        data_arr = np.asarray(data)
        n = data_arr.shape[0]
        if n < 3:
            return BCaResult(
                status="DEGENERATE",
                message=f"Sample size n={n} insufficient for BCa jackknife acceleration calculation (minimum n=3).",
            )

        # 1. Observed statistic
        try:
            theta_hat = float(statistic_fn(data_arr))
        except Exception as err:
            return BCaResult(
                status="DEGENERATE",
                message=f"Failed to calculate observed statistic: {err}",
            )

        if not np.isfinite(theta_hat):
            return BCaResult(
                status="DEGENERATE",
                message=f"Observed statistic is non-finite: {theta_hat}",
            )

        # 2. Bootstrap resample loop
        rng = np.random.default_rng(random_seed)
        boot_replicates = np.zeros(iterations, dtype=np.float64)

        for b in range(iterations):
            idx = rng.choice(n, size=n, replace=True)
            resampled = data_arr[idx]
            try:
                boot_replicates[b] = float(statistic_fn(resampled))
            except Exception:
                boot_replicates[b] = np.nan

        valid_reps = boot_replicates[np.isfinite(boot_replicates)]
        if len(valid_reps) < iterations * 0.5:
            return BCaResult(
                status="DEGENERATE",
                message="More than 50% of bootstrap iterations produced non-finite or invalid statistic values.",
            )

        # 3. Bias correction factor z0
        k = np.sum(valid_reps < theta_hat)
        b_valid = len(valid_reps)
        if k == 0:
            p0 = 0.5 / b_valid
        elif k == b_valid:
            p0 = (b_valid - 0.5) / b_valid
        else:
            p0 = k / b_valid

        z0 = float(norm.ppf(p0))

        # 4. Jackknife acceleration factor a
        jackknife_replicates = np.zeros(n, dtype=np.float64)
        for i in range(n):
            jack_data = np.delete(data_arr, i, axis=0)
            try:
                jackknife_replicates[i] = float(statistic_fn(jack_data))
            except Exception:
                jackknife_replicates[i] = np.nan

        valid_jack = jackknife_replicates[np.isfinite(jackknife_replicates)]
        if len(valid_jack) < n:
            return BCaResult(
                status="DEGENERATE",
                message="Jackknife leave-one-out estimation failed for one or more observations.",
            )

        theta_bar = float(np.mean(valid_jack))
        diffs = theta_bar - valid_jack
        s2 = float(np.sum(diffs**2))
        s3 = float(np.sum(diffs**3))

        # DEGENERATE BCa CASE: Zero jackknife variance
        if s2 <= 1e-12:
            return BCaResult(
                status="DEGENERATE",
                bias_z0=z0,
                acceleration_a=0.0,
                iterations=iterations,
                random_seed=random_seed,
                message="Jackknife variance is zero. BCa acceleration factor cannot be meaningfully calculated without percentile fallback.",
            )

        denom = 6.0 * (s2**1.5)
        a = float(s3 / denom)

        # 5. Adjusted quantiles
        alpha_l = (1.0 - confidence) / 2.0
        alpha_u = 1.0 - alpha_l
        z_alpha_l = float(norm.ppf(alpha_l))
        z_alpha_u = float(norm.ppf(alpha_u))

        num_l = z0 + z_alpha_l
        den_l = 1.0 - a * num_l
        alpha_1 = float(norm.cdf(z0 + num_l / den_l)) if abs(den_l) > 1e-10 else alpha_l

        num_u = z0 + z_alpha_u
        den_u = 1.0 - a * num_u
        alpha_2 = float(norm.cdf(z0 + num_u / den_u)) if abs(den_u) > 1e-10 else alpha_u

        alpha_1 = max(0.0005, min(0.9995, alpha_1))
        alpha_2 = max(0.0005, min(0.9995, alpha_2))

        ci_lower = float(np.percentile(valid_reps, 100.0 * alpha_1))
        ci_upper = float(np.percentile(valid_reps, 100.0 * alpha_2))

        if ci_lower > ci_upper:
            ci_lower, ci_upper = ci_upper, ci_lower

        return BCaResult(
            ci_lower=round(ci_lower, 6),
            ci_upper=round(ci_upper, 6),
            bias_z0=round(z0, 6),
            acceleration_a=round(a, 6),
            iterations=iterations,
            random_seed=random_seed,
            status="VALID",
            message=None,
        )
