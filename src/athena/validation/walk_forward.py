"""Walk Forward Validation Engine for ATHENA v2.

Implements anchored, rolling, and expanding walk-forward cross-validation,
fold split generation, fold backtesting, and out-of-sample equity curve aggregation.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

import numpy as np
import pyarrow as pa

from athena.core.exceptions import InsufficientDataError, ValidationEngineError
from athena.features import AbstractFeatureTransformer, FeaturePipeline
from athena.simulation.drag import AbstractDragModel
from athena.simulation.engine import Simulator
from athena.simulation.result import SimulationResult
from athena.strategy.base import AbstractStrategy
from athena.validation.base import AbstractValidator
from athena.validation.statistical import calculate_dsr, calculate_psr


class WalkForwardWindowType(StrEnum):
    """Supported walk-forward window expansion policies."""

    ROLLING = "rolling"
    ANCHORED = "anchored"
    EXPANDING = "expanding"


@dataclass(frozen=True)
class WalkForwardSplit:
    """Immutable single fold train/test index bounds container."""

    fold_index: int
    train_start: int
    train_end: int
    test_start: int
    test_end: int
    train_table: pa.Table
    test_table: pa.Table


@dataclass(frozen=True)
class WalkForwardResult:
    """Immutable aggregate walk-forward validation result container."""

    window_type: WalkForwardWindowType
    num_folds: int
    train_window_size: int
    test_window_size: int
    step_size: int
    fold_results: list[SimulationResult]
    aggregated_oos_equity: pa.Table
    aggregated_oos_returns: np.ndarray
    overall_sharpe_ratio: float
    overall_max_drawdown: float
    probabilistic_sharpe_ratio: float
    deflated_sharpe_ratio: float
    is_statistically_significant: bool

    def to_dict(self) -> dict[str, Any]:
        """Serialize walk-forward result summary to dictionary."""
        return {
            "window_type": str(self.window_type),
            "num_folds": self.num_folds,
            "train_window_size": self.train_window_size,
            "test_window_size": self.test_window_size,
            "step_size": self.step_size,
            "overall_sharpe_ratio": self.overall_sharpe_ratio,
            "overall_max_drawdown": self.overall_max_drawdown,
            "probabilistic_sharpe_ratio": self.probabilistic_sharpe_ratio,
            "deflated_sharpe_ratio": self.deflated_sharpe_ratio,
            "is_statistically_significant": self.is_statistically_significant,
            "fold_count": len(self.fold_results),
        }


class WalkForwardValidator(AbstractValidator):
    """Walk Forward Validation Engine executing anchored, rolling, and expanding out-of-sample backtests."""

    def __init__(
        self,
        window_type: WalkForwardWindowType | str = WalkForwardWindowType.ROLLING,
        train_window_size: int = 10000,
        test_window_size: int = 2500,
        step_size: int = 2500,
        purge_window: int = 0,
    ) -> None:
        super().__init__(name="WalkForwardValidator")
        if isinstance(window_type, str):
            window_type = WalkForwardWindowType(window_type.lower())
        if train_window_size <= 0:
            raise ValueError(f"train_window_size must be > 0, got {train_window_size}")
        if test_window_size <= 0:
            raise ValueError(f"test_window_size must be > 0, got {test_window_size}")
        if step_size <= 0:
            raise ValueError(f"step_size must be > 0, got {step_size}")
        if purge_window < 0:
            raise ValueError(f"purge_window must be >= 0, got {purge_window}")

        self.window_type = window_type
        self.train_window_size = train_window_size
        self.test_window_size = test_window_size
        self.step_size = step_size
        self.purge_window = purge_window

    def generate_splits(self, table: pa.Table) -> list[WalkForwardSplit]:
        """Generate deterministic walk-forward fold splits across a PyArrow Table.

        Args:
            table: Input market data PyArrow Table.

        Returns:
            List of immutable WalkForwardSplit containers.

        Raises:
            InsufficientDataError: If dataset row count is less than minimum required for 1 fold.
        """
        n = table.num_rows
        min_required = self.train_window_size + self.test_window_size
        if n < min_required:
            raise InsufficientDataError(
                f"Dataset row count ({n}) insufficient for walk-forward validation (minimum required: {min_required}).",
                context={"num_rows": n, "min_required": min_required},
            )

        splits: list[WalkForwardSplit] = []
        fold_idx = 0
        current_test_start = self.train_window_size

        while current_test_start < n:
            current_test_end = min(n, current_test_start + self.test_window_size)
            test_len = current_test_end - current_test_start
            if test_len <= 0:
                break

            test_start = current_test_start
            test_end = current_test_end

            if self.window_type in (WalkForwardWindowType.ANCHORED, WalkForwardWindowType.EXPANDING):
                train_start = 0
            else:  # ROLLING
                train_start = current_test_start - self.train_window_size

            train_end = max(train_start, test_start - self.purge_window)

            train_table = table.slice(train_start, train_end - train_start)
            test_table = table.slice(test_start, test_len)

            splits.append(
                WalkForwardSplit(
                    fold_index=fold_idx,
                    train_start=train_start,
                    train_end=train_end,
                    test_start=test_start,
                    test_end=test_end,
                    train_table=train_table,
                    test_table=test_table,
                )
            )

            fold_idx += 1
            current_test_start += self.step_size

        if not splits:
            raise InsufficientDataError(
                f"Zero fold splits generated for dataset row count ({n}).",
                context={"num_rows": n},
            )

        return splits

    def validate(self, *args: Any, **kwargs: Any) -> WalkForwardResult:
        """Execute validation workflow per AbstractValidator interface."""
        return self.evaluate(*args, **kwargs)

    def evaluate(
        self,
        table: pa.Table,
        transformers: list[AbstractFeatureTransformer],
        strategy: AbstractStrategy,
        drag_model: AbstractDragModel,
        initial_capital: float = 100000.0,
        benchmark_sharpe: float = 0.0,
        confidence_level: float = 0.95,
        trials_count: int = 1,
    ) -> WalkForwardResult:
        """Execute multi-fold out-of-sample walk-forward validation backtest.

        Args:
            table: Input market data PyArrow Table.
            transformers: Feature transformers list.
            strategy: Quantitative strategy instance.
            drag_model: Fee/slippage drag model instance.
            initial_capital: Initial portfolio capital.
            benchmark_sharpe: Target benchmark Sharpe ratio.
            confidence_level: Target statistical significance threshold.
            trials_count: Parameter trial count for DSR calculation.

        Returns:
            WalkForwardResult container with aggregated OOS performance metrics.

        Raises:
            ValidationEngineError: If calculation or fold evaluation fails.
        """
        try:
            splits = self.generate_splits(table)
            pipeline = FeaturePipeline(audit_leakage=True)
            simulator = Simulator(initial_capital=initial_capital)

            fold_results: list[SimulationResult] = []
            oos_equity_series: list[np.ndarray] = []
            oos_timestamp_series: list[pa.ChunkedArray] = []
            oos_symbol_series: list[pa.ChunkedArray] = []

            for split in splits:
                # OOS feature extraction
                feature_matrix_oos = pipeline.transform(split.test_table, transformers)
                signals_oos = strategy.generate_signals(feature_matrix_oos)
                sim_res_oos = simulator.run_simulation(split.test_table, signals_oos, drag_model)

                fold_results.append(sim_res_oos)

                eq_arr = sim_res_oos.equity_table["equity"].to_numpy()
                oos_equity_series.append(eq_arr)
                oos_timestamp_series.append(split.test_table["timestamp"])
                oos_symbol_series.append(split.test_table["symbol"])

            # Aggregate out-of-sample equity curve
            cat_timestamps = pa.concat_arrays([chunk.combine_chunks() for chunk in oos_timestamp_series])
            cat_symbols = pa.concat_arrays([chunk.combine_chunks() for chunk in oos_symbol_series])
            cat_equity = np.concatenate(oos_equity_series)

            # Rebase OOS equity curve continuously
            rebased_equity = np.zeros_like(cat_equity, dtype=np.float64)
            curr_capital = initial_capital
            idx_offset = 0

            for eq_arr in oos_equity_series:
                fold_len = len(eq_arr)
                if fold_len > 0 and eq_arr[0] > 0:
                    ret_mult = eq_arr / eq_arr[0]
                    rebased_equity[idx_offset : idx_offset + fold_len] = curr_capital * ret_mult
                    curr_capital = rebased_equity[idx_offset + fold_len - 1]
                idx_offset += fold_len

            agg_equity_table = pa.Table.from_arrays(
                [
                    cat_timestamps,
                    cat_symbols,
                    pa.array(rebased_equity, type=pa.float64()),
                    pa.array(rebased_equity - initial_capital, type=pa.float64()),
                ],
                names=["timestamp", "symbol", "equity", "pnl"],
            )

            # Calculate OOS return metrics
            oos_returns = np.diff(rebased_equity) / rebased_equity[:-1] if len(rebased_equity) > 1 else np.array([])
            std_ret = np.std(oos_returns, ddof=1) if len(oos_returns) > 1 else 0.0
            mean_ret = np.mean(oos_returns) if len(oos_returns) > 0 else 0.0

            overall_sharpe = float((mean_ret / std_ret) * np.sqrt(252)) if std_ret > 1e-12 else 0.0

            peaks = np.maximum.accumulate(rebased_equity)
            drawdowns = (rebased_equity - peaks) / peaks if len(rebased_equity) > 0 else np.array([0.0])
            overall_max_dd = float(np.min(drawdowns)) if len(drawdowns) > 0 else 0.0

            psr = calculate_psr(oos_returns, benchmark_sharpe) if len(oos_returns) >= 30 else 0.0
            dsr = calculate_dsr(oos_returns, trials_count, benchmark_sharpe) if len(oos_returns) >= 30 else 0.0
            is_sig = bool(dsr >= confidence_level)

            return WalkForwardResult(
                window_type=self.window_type,
                num_folds=len(splits),
                train_window_size=self.train_window_size,
                test_window_size=self.test_window_size,
                step_size=self.step_size,
                fold_results=fold_results,
                aggregated_oos_equity=agg_equity_table,
                aggregated_oos_returns=oos_returns,
                overall_sharpe_ratio=overall_sharpe,
                overall_max_drawdown=overall_max_dd,
                probabilistic_sharpe_ratio=psr,
                deflated_sharpe_ratio=dsr,
                is_statistically_significant=is_sig,
            )

        except (InsufficientDataError, ValueError) as err:
            raise err
        except Exception as err:
            raise ValidationEngineError(f"Walk-forward validation execution failed: {err}") from err
