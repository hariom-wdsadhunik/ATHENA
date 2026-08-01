"""Statistical hypothesis validation engine for ATHENA v2.

Implements Probabilistic Sharpe Ratio (PSR), Deflated Sharpe Ratio (DSR),
and StatisticalValidator hypothesis decision gates.
"""

from typing import Any

import numpy as np
from scipy.stats import kurtosis, norm, skew

from athena.core.constants import (
    DEFAULT_BENCHMARK_SHARPE,
    DEFAULT_CONFIDENCE_LEVEL,
    MIN_STATISTICAL_SAMPLES,
)
from athena.core.exceptions import InsufficientDataError
from athena.models.research import Metric, ValidationResult
from athena.simulation.result import SimulationResult
from athena.validation.base import AbstractValidator


def calculate_psr(
    returns: np.ndarray,
    benchmark_sharpe: float = DEFAULT_BENCHMARK_SHARPE,
) -> float:
    """Calculate Probabilistic Sharpe Ratio (PSR) for a returns series.

    PSR = Z( (hat_SR - SR*) * sqrt(T - 1) / sqrt(1 - gamma3*hat_SR + (gamma4 - 1)/4 * hat_SR^2) )

    Args:
        returns: Array of period returns.
        benchmark_sharpe: Target benchmark Sharpe ratio (SR*).

    Returns:
        PSR probability score in [0.0, 1.0].

    Raises:
        InsufficientDataError: If returns length < MIN_STATISTICAL_SAMPLES.
    """
    n = len(returns)
    if n < MIN_STATISTICAL_SAMPLES:
        raise InsufficientDataError(
            f"Insufficient data for PSR calculation: require >= {MIN_STATISTICAL_SAMPLES} samples, got {n}",
            context={"num_samples": n, "min_required": MIN_STATISTICAL_SAMPLES},
        )

    std_dev = np.std(returns, ddof=1)
    if std_dev < 1e-12:
        return 0.0

    mean_ret = np.mean(returns)
    sr_hat = mean_ret / std_dev

    gamma3 = float(skew(returns))
    gamma4 = float(kurtosis(returns, fisher=False))  # Pearson kurtosis (normal = 3)

    denom = np.sqrt(max(1e-12, 1.0 - gamma3 * sr_hat + ((gamma4 - 1.0) / 4.0) * (sr_hat**2)))
    z_stat = (sr_hat - benchmark_sharpe) * np.sqrt(n - 1) / denom
    return float(norm.cdf(z_stat))


def calculate_dsr(
    returns: np.ndarray,
    trials_count: int = 1,
    benchmark_sharpe: float = DEFAULT_BENCHMARK_SHARPE,
    var_sharpe: float = 1.0,
) -> float:
    """Calculate Deflated Sharpe Ratio (DSR) correcting for multiple testing (p-hacking).

    Args:
        returns: Array of period returns.
        trials_count: Total parameter search trial iterations count (N).
        benchmark_sharpe: Target benchmark Sharpe ratio.
        var_sharpe: Variance of Sharpe ratios across N trials.

    Returns:
        DSR probability score in [0.0, 1.0].
    """

    if trials_count <= 1:
        return calculate_psr(returns, benchmark_sharpe)

    # Euler-Mascheroni constant approximation for expected max of N Gaussian trials
    gamma_em = 0.5772156649015328
    e = np.e

    z_part1 = (1.0 - gamma_em) * norm.ppf(1.0 - 1.0 / trials_count)
    z_part2 = gamma_em * norm.ppf(1.0 - 1.0 / (trials_count * e))
    sr_adjusted_star = float(np.sqrt(var_sharpe) * (z_part1 + z_part2))

    target_sr = max(benchmark_sharpe, sr_adjusted_star)
    return calculate_psr(returns, target_sr)


class StatisticalValidator(AbstractValidator):
    """Evaluates backtest simulation outputs against statistical hypothesis gates."""

    def __init__(self, benchmark_sharpe: float = DEFAULT_BENCHMARK_SHARPE, confidence_level: float = DEFAULT_CONFIDENCE_LEVEL) -> None:
        super().__init__(name="StatisticalValidator")
        self.benchmark_sharpe = benchmark_sharpe
        self.confidence_level = confidence_level

    def validate(self, *args: Any, **kwargs: Any) -> Any:
        """Execute validation workflow per AbstractValidator interface."""
        return self.evaluate(*args, **kwargs)

    def evaluate(self, sim_result: SimulationResult, trials_count: int = 1) -> ValidationResult:
        """Evaluate backtest simulation outputs and produce a ValidationResult.

        Args:
            sim_result: Completed SimulationResult output.
            trials_count: Total trial attempts count (N).

        Returns:
            ValidationResult domain model.

        Raises:
            InsufficientDataError: If returns series length is insufficient for analysis.
        """

        equity = sim_result.equity_table["equity"].to_numpy()
        if len(equity) < MIN_STATISTICAL_SAMPLES + 1:
            raise InsufficientDataError(
                f"Equity curve length ({len(equity)}) insufficient for statistical validation.",
                context={"equity_length": len(equity)},
            )

        returns = np.diff(equity) / equity[:-1]

        psr = calculate_psr(returns, self.benchmark_sharpe)
        dsr = calculate_dsr(returns, trials_count, self.benchmark_sharpe)

        p_value = float(1.0 - dsr)
        is_statistically_significant = dsr >= self.confidence_level

        metrics = [
            Metric(name="total_return", value=sim_result.total_return, unit="%"),
            Metric(name="sharpe_ratio", value=sim_result.sharpe_ratio, unit="ratio"),
            Metric(name="max_drawdown", value=sim_result.max_drawdown, unit="%"),
            Metric(name="probabilistic_sharpe_ratio", value=psr, unit="prob"),
            Metric(name="deflated_sharpe_ratio", value=dsr, unit="prob"),
        ]

        return ValidationResult(
            experiment_id="exp_validated",
            probabilistic_sharpe_ratio=psr,
            deflated_sharpe_ratio=dsr,
            p_value=p_value,
            is_statistically_significant=is_statistically_significant,
            metrics=metrics,
        )
