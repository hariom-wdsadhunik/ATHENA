"""Stationary Block BCa Bootstrap Engine for ATHENA R002.

Enforces:
  - D-R002-04: Matched trading-day block preservation (resampling indivisible daily blocks D_i).
  - D-R002-13: 5-day stationary block bootstrap with B=2,000 iterations.
  - Fail-closed degeneracy protocol: Jackknife acceleration divergence leaves BCa CI as DEGENERATE.
  - Strict isolation: Percentile bootstrap is an auxiliary diagnostic only and never substituted.
"""

import math
from collections.abc import Callable

import numpy as np
from scipy.stats import norm

from athena.research.r002.models import (
    BCaConfidenceInterval,
    BootstrapStatus,
    PercentileConfidenceInterval,
)


class StationaryBlockBootstrap:
    """Stationary block bootstrap engine for matched trading-day observations."""

    @classmethod
    def generate_block_indices(
        cls,
        n: int,
        mean_block_length: float = 5.0,
        rng: np.random.Generator | None = None,
    ) -> np.ndarray:
        """Generate stationary block bootstrap indices of length n using geometric block distribution.

        Args:
            n: Target sample size (number of daily blocks).
            mean_block_length: Expected block length L (default 5.0 days).
            rng: NumPy random generator.

        Returns:
            1D array of sampled row indices of length n.
        """
        if rng is None:
            rng = np.random.default_rng(42)

        indices = np.zeros(n, dtype=np.int64)
        p_new_block = 1.0 / max(1.0, mean_block_length)

        current_idx = int(rng.integers(0, n))
        for step in range(n):
            if step > 0 and rng.random() < p_new_block:
                current_idx = int(rng.integers(0, n))
            else:
                if step > 0:
                    current_idx = (current_idx + 1) % n
            indices[step] = current_idx

        return indices

    @classmethod
    def compute_bca_ci(
        cls,
        data: np.ndarray,
        statistic_fn: Callable[[np.ndarray], float],
        iterations: int = 2000,
        random_seed: int = 42,
        confidence: float = 0.95,
        mean_block_length: float = 5.0,
    ) -> BCaConfidenceInterval:
        """Compute true BCa 95% confidence interval using 5-day stationary block bootstrap.

        Args:
            data: Input 2D array where axis 0 represents daily blocks D_i.
            statistic_fn: Callable mapping data slice to a scalar float metric (e.g. r_rb).
            iterations: Number of bootstrap iterations (default 2,000).
            random_seed: Deterministic RNG seed (default 42).
            confidence: Target confidence level (default 0.95).
            mean_block_length: Mean block length in trading days (default 5.0).

        Returns:
            BCaConfidenceInterval with exact limits or DEGENERATE status.
        """
        data_arr = np.asarray(data)
        n = data_arr.shape[0]

        if n < 20:
            return BCaConfidenceInterval(
                lower=None,
                upper=None,
                point_estimate=float("nan"),
                confidence_level=confidence,
                iterations=iterations,
                status=BootstrapStatus.NOT_AVAILABLE,
                message=f"Sample size n={n} insufficient for reliable block bootstrap (minimum n=20).",
            )

        try:
            theta_hat = float(statistic_fn(data_arr))
        except Exception as err:
            return BCaConfidenceInterval(
                lower=None,
                upper=None,
                point_estimate=float("nan"),
                confidence_level=confidence,
                iterations=iterations,
                status=BootstrapStatus.DEGENERATE,
                message=f"Failed to evaluate point estimate: {err}",
            )

        if not math.isfinite(theta_hat):
            return BCaConfidenceInterval(
                lower=None,
                upper=None,
                point_estimate=float("nan"),
                confidence_level=confidence,
                iterations=iterations,
                status=BootstrapStatus.DEGENERATE,
                message=f"Point estimate is non-finite: {theta_hat}",
            )

        rng = np.random.default_rng(random_seed)
        boot_reps = np.zeros(iterations, dtype=np.float64)

        for b in range(iterations):
            idx = cls.generate_block_indices(n=n, mean_block_length=mean_block_length, rng=rng)
            resampled_data = data_arr[idx]
            try:
                stat_val = float(statistic_fn(resampled_data))
                boot_reps[b] = stat_val if math.isfinite(stat_val) else np.nan
            except Exception:
                boot_reps[b] = np.nan

        valid_reps = boot_reps[np.isfinite(boot_reps)]
        b_valid = len(valid_reps)

        if b_valid < iterations * 0.75:
            return BCaConfidenceInterval(
                lower=None,
                upper=None,
                point_estimate=theta_hat,
                confidence_level=confidence,
                iterations=iterations,
                status=BootstrapStatus.DEGENERATE,
                message="More than 25% of bootstrap iterations produced invalid or non-finite replicates.",
            )

        # 1. Bias-correction parameter z0
        k = int(np.sum(valid_reps < theta_hat))
        if k == 0:
            p0 = 0.5 / b_valid
        elif k == b_valid:
            p0 = (b_valid - 0.5) / b_valid
        else:
            p0 = k / b_valid

        z0 = float(norm.ppf(p0))

        # 2. Acceleration parameter a via leave-one-out jackknife across daily blocks
        jackknife_reps = np.zeros(n, dtype=np.float64)
        for i in range(n):
            mask = np.ones(n, dtype=bool)
            mask[i] = False
            jack_data = data_arr[mask]
            try:
                j_stat = float(statistic_fn(jack_data))
                jackknife_reps[i] = j_stat if math.isfinite(j_stat) else theta_hat
            except Exception:
                jackknife_reps[i] = theta_hat

        j_mean = float(np.mean(jackknife_reps))
        diffs = j_mean - jackknife_reps
        num = float(np.sum(diffs**3))
        denom = float(6.0 * (np.sum(diffs**2) ** 1.5))

        # Fail-closed degeneracy check (D-R002-13)
        if denom <= 1e-12 or not math.isfinite(denom) or not math.isfinite(num):
            return BCaConfidenceInterval(
                lower=None,
                upper=None,
                point_estimate=theta_hat,
                confidence_level=confidence,
                iterations=iterations,
                status=BootstrapStatus.DEGENERATE,
                message="Jackknife acceleration denominator is degenerate (near-zero variance).",
                bias_correction_z0=z0,
                acceleration_a=None,
            )

        a = float(num / denom)
        if not math.isfinite(a) or abs(a) > 1.0:
            return BCaConfidenceInterval(
                lower=None,
                upper=None,
                point_estimate=theta_hat,
                confidence_level=confidence,
                iterations=iterations,
                status=BootstrapStatus.DEGENERATE,
                message=f"Acceleration parameter a={a} diverged or non-finite.",
                bias_correction_z0=z0,
                acceleration_a=a,
            )

        # 3. Adjusted quantiles
        alpha_lower = (1.0 - confidence) / 2.0
        alpha_upper = 1.0 - alpha_lower

        z_l = float(norm.ppf(alpha_lower))
        z_u = float(norm.ppf(alpha_upper))

        denom_l = 1.0 - a * (z0 + z_l)
        denom_u = 1.0 - a * (z0 + z_u)

        if abs(denom_l) <= 1e-6 or abs(denom_u) <= 1e-6:
            return BCaConfidenceInterval(
                lower=None,
                upper=None,
                point_estimate=theta_hat,
                confidence_level=confidence,
                iterations=iterations,
                status=BootstrapStatus.DEGENERATE,
                message="BCa adjusted quantile denominator singularity.",
                bias_correction_z0=z0,
                acceleration_a=a,
            )

        adj_alpha_l = float(norm.cdf(z0 + (z0 + z_l) / denom_l))
        adj_alpha_u = float(norm.cdf(z0 + (z0 + z_u) / denom_u))

        adj_alpha_l = max(0.001, min(0.999, adj_alpha_l))
        adj_alpha_u = max(0.001, min(0.999, adj_alpha_u))

        lower_val = float(np.percentile(valid_reps, 100.0 * adj_alpha_l))
        upper_val = float(np.percentile(valid_reps, 100.0 * adj_alpha_u))

        return BCaConfidenceInterval(
            lower=lower_val,
            upper=upper_val,
            point_estimate=theta_hat,
            confidence_level=confidence,
            iterations=iterations,
            status=BootstrapStatus.VALID,
            message="",
            bias_correction_z0=z0,
            acceleration_a=a,
        )

    @classmethod
    def compute_percentile_ci(
        cls,
        data: np.ndarray,
        statistic_fn: Callable[[np.ndarray], float],
        iterations: int = 2000,
        random_seed: int = 42,
        confidence: float = 0.95,
        mean_block_length: float = 5.0,
    ) -> PercentileConfidenceInterval:
        """Compute auxiliary diagnostic percentile bootstrap interval (D-R002-13)."""
        data_arr = np.asarray(data)
        n = data_arr.shape[0]
        rng = np.random.default_rng(random_seed)

        theta_hat = float(statistic_fn(data_arr))
        boot_reps = np.zeros(iterations, dtype=np.float64)

        for b in range(iterations):
            idx = cls.generate_block_indices(n=n, mean_block_length=mean_block_length, rng=rng)
            try:
                boot_reps[b] = float(statistic_fn(data_arr[idx]))
            except Exception:
                boot_reps[b] = np.nan

        valid_reps = boot_reps[np.isfinite(boot_reps)]
        if len(valid_reps) == 0:
            return PercentileConfidenceInterval(
                lower=float("nan"),
                upper=float("nan"),
                point_estimate=theta_hat,
                confidence_level=confidence,
                is_auxiliary_diagnostic=True,
            )

        alpha_lower = (1.0 - confidence) / 2.0 * 100.0
        alpha_upper = (1.0 - (1.0 - confidence) / 2.0) * 100.0

        lower_val = float(np.percentile(valid_reps, alpha_lower))
        upper_val = float(np.percentile(valid_reps, alpha_upper))

        return PercentileConfidenceInterval(
            lower=lower_val,
            upper=upper_val,
            point_estimate=theta_hat,
            confidence_level=confidence,
            is_auxiliary_diagnostic=True,
        )
