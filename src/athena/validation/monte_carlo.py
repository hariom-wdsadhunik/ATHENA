"""Monte Carlo Validation Engine for ATHENA v2.

Implements MonteCarloResampler (Trade Order Shuffle, I.I.D. Bootstrap, Politis & Romano Stationary Bootstrap),
MonteCarloResult container, and MonteCarloValidator inheriting from AbstractValidator.
"""

from dataclasses import dataclass
from enum import StrEnum
import math
from typing import Any

import numpy as np
import pyarrow as pa

from athena.core.exceptions import InsufficientDataError, ValidationEngineError
from athena.features import AbstractFeatureTransformer
from athena.simulation.drag import AbstractDragModel
from athena.simulation.result import SimulationResult
from athena.strategy.base import AbstractStrategy
from athena.validation.base import AbstractValidator


class MonteCarloResamplingMethod(StrEnum):
    """Supported Monte Carlo resampling algorithms."""

    TRADE_SHUFFLE = "trade_shuffle"
    BOOTSTRAP = "bootstrap"
    STATIONARY_BOOTSTRAP = "stationary_bootstrap"


@dataclass(frozen=True)
class MonteCarloResult:
    """Immutable aggregate Monte Carlo validation result container."""

    resampling_method: MonteCarloResamplingMethod
    iterations: int
    random_seed: int | None
    confidence_level: float
    block_length: int
    mean_return: float
    median_return: float
    return_distribution: np.ndarray
    max_drawdown_distribution: np.ndarray
    sharpe_distribution: np.ndarray
    psr_distribution: np.ndarray
    dsr_distribution: np.ndarray
    worst_case_return: float
    best_case_return: float
    p5_return: float
    p95_return: float
    confidence_interval: tuple[float, float]
    probability_of_loss: float
    probability_exceeding_target: float

    def to_dict(self) -> dict[str, Any]:
        """Serialize Monte Carlo validation result summary to dictionary."""
        return {
            "resampling_method": str(self.resampling_method),
            "iterations": self.iterations,
            "random_seed": self.random_seed,
            "confidence_level": self.confidence_level,
            "block_length": self.block_length,
            "mean_return": self.mean_return,
            "median_return": self.median_return,
            "worst_case_return": self.worst_case_return,
            "best_case_return": self.best_case_return,
            "p5_return": self.p5_return,
            "p95_return": self.p95_return,
            "confidence_interval": list(self.confidence_interval),
            "probability_of_loss": self.probability_of_loss,
            "probability_exceeding_target": self.probability_exceeding_target,
            "median_sharpe": float(np.median(self.sharpe_distribution)) if len(self.sharpe_distribution) > 0 else 0.0,
            "worst_max_drawdown": float(np.min(self.max_drawdown_distribution)) if len(self.max_drawdown_distribution) > 0 else 0.0,
        }


class MonteCarloResampler:
    """Production-grade time-series and trade log Monte Carlo resampling algorithms."""

    @staticmethod
    def trade_shuffle(series: np.ndarray, rng: np.random.Generator) -> np.ndarray:
        """Permute input array randomly without replacement."""
        shuffled = series.copy()
        rng.shuffle(shuffled)
        return shuffled

    @staticmethod
    def bootstrap(series: np.ndarray, rng: np.random.Generator) -> np.ndarray:
        """Sample elements randomly with replacement (i.i.d. bootstrap)."""
        n = len(series)
        indices = rng.integers(0, n, size=n)
        return series[indices]

    @staticmethod
    def stationary_bootstrap(series: np.ndarray, block_length: int, rng: np.random.Generator) -> np.ndarray:
        """Politis & Romano (1994) Stationary Bootstrap with geometric block lengths."""
        n = len(series)
        if n == 0:
            return np.array([], dtype=series.dtype)

        p = 1.0 / max(1, block_length)
        resampled = np.empty(n, dtype=series.dtype)
        curr_idx = 0

        while curr_idx < n:
            start_pos = int(rng.integers(0, n))
            geom_block = int(rng.geometric(p))
            b_len = min(geom_block, n - curr_idx)

            for i in range(b_len):
                resampled[curr_idx + i] = series[(start_pos + i) % n]

            curr_idx += b_len

        return resampled


class MonteCarloValidator(AbstractValidator):
    """Monte Carlo Validation Engine executing production-grade stochastic resampling backtest simulations."""

    def __init__(
        self,
        iterations: int = 1000,
        resampling_method: MonteCarloResamplingMethod | str = MonteCarloResamplingMethod.BOOTSTRAP,
        random_seed: int | None = 42,
        confidence_level: float = 0.95,
        block_length: int = 10,
    ) -> None:
        super().__init__(name="MonteCarloValidator")
        if isinstance(resampling_method, str):
            resampling_method = MonteCarloResamplingMethod(resampling_method.lower())
        if iterations <= 0:
            raise ValueError(f"iterations must be > 0, got {iterations}")
        if confidence_level < 0.5 or confidence_level > 0.999:
            raise ValueError(f"confidence_level must be in [0.5, 0.999], got {confidence_level}")
        if block_length <= 0:
            raise ValueError(f"block_length must be > 0, got {block_length}")

        self.iterations = iterations
        self.resampling_method = resampling_method
        self.random_seed = random_seed
        self.confidence_level = confidence_level
        self.block_length = block_length

    def validate(self, *args: Any, **kwargs: Any) -> MonteCarloResult:
        """Execute validation workflow per AbstractValidator interface."""
        return self.evaluate(*args, **kwargs)

    def evaluate(
        self,
        table: pa.Table | SimulationResult | np.ndarray,
        transformers: list[AbstractFeatureTransformer] | None = None,
        strategy: AbstractStrategy | None = None,
        drag_model: AbstractDragModel | None = None,
        initial_capital: float = 100000.0,
        benchmark_sharpe: float = 0.0,
        confidence_level: float | None = None,
        trials_count: int = 1,
    ) -> MonteCarloResult:
        """Execute Monte Carlo stochastic resampling validation."""
        try:
            target_confidence = confidence_level if confidence_level is not None else self.confidence_level

            # Extract 1D return series
            if isinstance(table, SimulationResult):
                eq = table.equity_table["equity"].to_numpy()
                returns = np.diff(eq) / eq[:-1] if len(eq) > 1 else np.array([])
            elif isinstance(table, pa.Table):
                eq = table["close"].to_numpy() if "close" in table.column_names else table["equity"].to_numpy()
                returns = np.diff(eq) / eq[:-1] if len(eq) > 1 else np.array([])
            elif isinstance(table, np.ndarray):
                returns = table
            else:
                raise ValueError(f"Unsupported table input type: {type(table)}")

            n = len(returns)
            if n < 5:
                raise InsufficientDataError(
                    f"Sample count ({n}) insufficient for Monte Carlo validation (minimum required: 5).",
                    context={"num_samples": n},
                )

            rng = np.random.default_rng(self.random_seed)

            return_dist = np.zeros(self.iterations, dtype=np.float64)
            max_dd_dist = np.zeros(self.iterations, dtype=np.float64)
            sharpe_dist = np.zeros(self.iterations, dtype=np.float64)
            psr_dist = np.zeros(self.iterations, dtype=np.float64)
            dsr_dist = np.zeros(self.iterations, dtype=np.float64)

            sqrt_2 = math.sqrt(2.0)
            sqrt_n_minus_1 = math.sqrt(n - 1.0)

            # Pre-compute log returns for SIMD cumulative sum speed
            log_returns_base = np.log1p(returns)

            # High-performance SIMD iteration loop
            for i in range(self.iterations):
                if self.resampling_method == MonteCarloResamplingMethod.TRADE_SHUFFLE:
                    resampled_log_ret = MonteCarloResampler.trade_shuffle(log_returns_base, rng)
                    resampled_ret = np.expm1(resampled_log_ret)
                elif self.resampling_method == MonteCarloResamplingMethod.STATIONARY_BOOTSTRAP:
                    resampled_ret = MonteCarloResampler.stationary_bootstrap(returns, self.block_length, rng)
                    resampled_log_ret = np.log1p(resampled_ret)
                else:  # BOOTSTRAP
                    indices = rng.integers(0, n, size=n)
                    resampled_log_ret = log_returns_base[indices]
                    resampled_ret = returns[indices]

                # SIMD log cumulative sum & peak accumulation
                log_cum = np.cumsum(resampled_log_ret)
                return_dist[i] = math.expm1(float(log_cum[-1]))

                mean_r = float(np.mean(resampled_ret))
                std_r = float(np.std(resampled_ret, ddof=1))
                sharpe = float((mean_r / std_r) * math.sqrt(252.0)) if std_r > 1e-12 else 0.0
                sharpe_dist[i] = sharpe

                log_peaks = np.maximum.accumulate(log_cum)
                max_dd_dist[i] = float(np.expm1(np.min(log_cum - log_peaks)))

                if n >= 30 and std_r > 1e-12:
                    diff = resampled_ret - mean_r
                    m2 = float(np.mean(diff**2))
                    m3 = float(np.mean(diff**3))
                    m4 = float(np.mean(diff**4))
                    m2_safe = max(1e-12, m2)
                    skew_val = m3 / (m2_safe**1.5)
                    kurt_val = (m4 / (m2_safe**2)) - 3.0

                    sr_hat = mean_r / std_r
                    denom_sq = max(1e-12, 1.0 - skew_val * sr_hat + ((kurt_val + 2.0) / 4.0) * (sr_hat**2))
                    z_psr = (sr_hat - benchmark_sharpe) * sqrt_n_minus_1 / math.sqrt(denom_sq)
                    psr_val = 0.5 * (1.0 + math.erf(z_psr / sqrt_2))
                    psr_dist[i] = psr_val

                    if trials_count > 1:
                        gamma_em = 0.5772156649015328
                        e_val = math.e
                        z_p1 = (1.0 - gamma_em) * math.sqrt(2.0) * math.erfinv(2.0 * (1.0 - 1.0 / trials_count) - 1.0)
                        z_p2 = gamma_em * math.sqrt(2.0) * math.erfinv(2.0 * (1.0 - 1.0 / (trials_count * e_val)) - 1.0)
                        sr_adj_star = float(math.sqrt(1.0 / (n - 1.0)) * (z_p1 + z_p2))
                        target_sr = max(benchmark_sharpe, sr_adj_star)
                        z_dsr = (sr_hat - target_sr) * sqrt_n_minus_1 / math.sqrt(denom_sq)
                        dsr_dist[i] = 0.5 * (1.0 + math.erf(z_dsr / sqrt_2))
                    else:
                        dsr_dist[i] = psr_val

            # Calculate distribution statistics
            mean_ret = float(np.mean(return_dist))
            median_ret = float(np.median(return_dist))
            worst_ret = float(np.min(return_dist))
            best_ret = float(np.max(return_dist))

            p5 = float(np.percentile(return_dist, 5.0))
            p95 = float(np.percentile(return_dist, 95.0))

            lower_p = (1.0 - target_confidence) / 2.0 * 100.0
            upper_p = (1.0 - (1.0 - target_confidence) / 2.0) * 100.0
            ci_lower = float(np.percentile(return_dist, lower_p))
            ci_upper = float(np.percentile(return_dist, upper_p))

            prob_loss = float(np.mean(return_dist < 0.0))
            prob_exceed = float(np.mean(sharpe_dist >= benchmark_sharpe))

            return MonteCarloResult(
                resampling_method=self.resampling_method,
                iterations=self.iterations,
                random_seed=self.random_seed,
                confidence_level=target_confidence,
                block_length=self.block_length,
                mean_return=mean_ret,
                median_return=median_ret,
                return_distribution=return_dist,
                max_drawdown_distribution=max_dd_dist,
                sharpe_distribution=sharpe_dist,
                psr_distribution=psr_dist,
                dsr_distribution=dsr_dist,
                worst_case_return=worst_ret,
                best_case_return=best_ret,
                p5_return=p5,
                p95_return=p95,
                confidence_interval=(ci_lower, ci_upper),
                probability_of_loss=prob_loss,
                probability_exceeding_target=prob_exceed,
            )

        except (InsufficientDataError, ValueError) as err:
            raise err
        except Exception as err:
            raise ValidationEngineError(f"Monte Carlo validation execution failed: {err}") from err
