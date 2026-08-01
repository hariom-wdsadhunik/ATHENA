"""Combinatorial Purged Cross-Validation (CPCV) for ATHENA v2.

Implements CPCVSplitter, CPCVPathReconstructor, and CPCVValidator inheriting from AbstractValidator.
Supports N-choose-k combinations, purging, embargoing, and continuous OOS path reconstruction.
"""

import itertools
from dataclasses import dataclass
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


@dataclass(frozen=True)
class CVSplit:
    """Immutable legacy split container for backward compatibility."""

    train_indices: np.ndarray
    test_indices: np.ndarray


@dataclass(frozen=True)
class CPCVSplit:
    """Immutable single combinatorial fold split container holding train/test PyArrow tables and index masks."""

    combination_id: int
    test_fold_indices: tuple[int, ...]
    train_indices: np.ndarray
    test_indices: np.ndarray
    train_table: pa.Table
    test_table: pa.Table


@dataclass(frozen=True)
class CPCVPathResult:
    """Immutable aggregate out-of-sample backtest result for a single reconstructed continuous path."""

    path_id: int
    equity_table: pa.Table
    returns: np.ndarray
    sharpe_ratio: float
    max_drawdown: float
    probabilistic_sharpe_ratio: float


@dataclass(frozen=True)
class CPCVResult:
    """Immutable aggregate CPCV validation result container across all combinations and paths."""

    n_splits: int
    k_test_folds: int
    num_combinations: int
    num_paths: int
    purge_window: int
    embargo_window: int
    combination_results: list[SimulationResult]
    path_results: list[CPCVPathResult]
    median_sharpe_ratio: float
    min_sharpe_ratio: float
    max_sharpe_ratio: float
    sharpe_ratio_std: float
    overall_max_drawdown: float
    deflated_sharpe_ratio: float
    is_statistically_significant: bool

    def to_dict(self) -> dict[str, Any]:
        """Serialize CPCV validation result summary to dictionary."""
        return {
            "n_splits": self.n_splits,
            "k_test_folds": self.k_test_folds,
            "num_combinations": self.num_combinations,
            "num_paths": self.num_paths,
            "purge_window": self.purge_window,
            "embargo_window": self.embargo_window,
            "median_sharpe_ratio": self.median_sharpe_ratio,
            "min_sharpe_ratio": self.min_sharpe_ratio,
            "max_sharpe_ratio": self.max_sharpe_ratio,
            "sharpe_ratio_std": self.sharpe_ratio_std,
            "overall_max_drawdown": self.overall_max_drawdown,
            "deflated_sharpe_ratio": self.deflated_sharpe_ratio,
            "is_statistically_significant": self.is_statistically_significant,
            "combination_count": len(self.combination_results),
            "path_count": len(self.path_results),
        }


class CombinatorialPurgedCV:
    """Legacy backward-compatible wrapper generator around CPCVSplitter."""

    def __init__(self, n_splits: int = 5, purge_window: int = 5, embargo_window: int = 5) -> None:
        self.splitter = CPCVSplitter(n_splits=n_splits, k_test_folds=1, purge_window=purge_window, embargo_window=embargo_window)

    def split(self, num_samples: int) -> list[CVSplit]:
        """Generate purged and embargoed train/test index splits across num_samples."""
        # Minimal dummy table for index generation
        dummy_table = pa.Table.from_arrays([pa.array(np.arange(num_samples))], names=["close"])
        cpcv_splits = self.splitter.generate_splits(dummy_table)
        return [CVSplit(train_indices=s.train_indices, test_indices=s.test_indices) for s in cpcv_splits]


class CPCVSplitter:
    """Combinatorial Purged & Embargoed Splitter producing N-choose-k fold index bounds and PyArrow Table slices."""

    def __init__(
        self,
        n_splits: int = 5,
        k_test_folds: int = 2,
        purge_window: int = 10,
        embargo_window: int = 10,
    ) -> None:
        if n_splits < 2:
            raise ValueError(f"n_splits must be >= 2, got {n_splits}")
        if k_test_folds < 1 or k_test_folds >= n_splits:
            raise ValueError(f"k_test_folds must satisfy 1 <= k < n_splits ({n_splits}), got {k_test_folds}")
        if purge_window < 0:
            raise ValueError(f"purge_window must be >= 0, got {purge_window}")
        if embargo_window < 0:
            raise ValueError(f"embargo_window must be >= 0, got {embargo_window}")

        self.n_splits = n_splits
        self.k_test_folds = k_test_folds
        self.purge_window = purge_window
        self.embargo_window = embargo_window

    def generate_splits(self, table: pa.Table) -> list[CPCVSplit]:
        """Generate deterministic combinatorial purged & embargoed splits across a PyArrow Table.

        Args:
            table: Input market data PyArrow Table.

        Returns:
            List of immutable CPCVSplit containers.

        Raises:
            InsufficientDataError: If dataset row count is too small for n_splits.
        """
        n = table.num_rows
        min_required = self.n_splits * 2
        if n < min_required:
            raise InsufficientDataError(
                f"Dataset row count ({n}) insufficient for {self.n_splits}-split CPCV (minimum required: {min_required}).",
                context={"num_rows": n, "n_splits": self.n_splits},
            )

        fold_bounds: list[tuple[int, int]] = []
        fold_size = n // self.n_splits
        for i in range(self.n_splits):
            f_start = i * fold_size
            f_end = (i + 1) * fold_size if i < self.n_splits - 1 else n
            fold_bounds.append((f_start, f_end))

        combinations = list(itertools.combinations(range(self.n_splits), self.k_test_folds))
        splits: list[CPCVSplit] = []

        all_indices = np.arange(n)

        for comb_idx, test_folds in enumerate(combinations):
            excluded_mask = np.zeros(n, dtype=bool)
            test_mask = np.zeros(n, dtype=bool)

            for f_idx in test_folds:
                f_start, f_end = fold_bounds[f_idx]
                test_mask[f_start:f_end] = True

                p_start = max(0, f_start - self.purge_window)
                e_end = min(n, f_end + self.embargo_window)
                excluded_mask[p_start:e_end] = True

            train_indices = all_indices[~excluded_mask]
            test_indices = all_indices[test_mask]

            train_table = table.take(pa.array(train_indices))
            test_table = table.take(pa.array(test_indices))

            splits.append(
                CPCVSplit(
                    combination_id=comb_idx,
                    test_fold_indices=test_folds,
                    train_indices=train_indices,
                    test_indices=test_indices,
                    train_table=train_table,
                    test_table=test_table,
                )
            )

        return splits


class CPCVPathReconstructor:
    """Reconstructs continuous out-of-sample equity paths from combinatorial backtest fold results."""

    def reconstruct_paths(
        self,
        table: pa.Table,
        splits: list[CPCVSplit],
        combination_results: list[SimulationResult],
        initial_capital: float = 100000.0,
        benchmark_sharpe: float = 0.0,
    ) -> list[CPCVPathResult]:
        """Reconstruct N_paths continuous, non-overlapping OOS equity paths.

        Args:
            table: Master dataset PyArrow table.
            splits: Generated CPCVSplit list.
            combination_results: Simulation results for each combination.
            initial_capital: Account starting capital.
            benchmark_sharpe: Target benchmark Sharpe ratio.

        Returns:
            List of CPCVPathResult instances.
        """
        n_splits = max(s.test_fold_indices[-1] for s in splits) + 1 if splits else 1

        # Map each test fold to the list of combination indices that evaluated it
        fold_to_combs: dict[int, list[int]] = {f: [] for f in range(n_splits)}
        for s in splits:
            for f in s.test_fold_indices:
                fold_to_combs[f].append(s.combination_id)

        # Number of paths = C(n_splits - 1, k_test_folds - 1)
        num_paths = len(fold_to_combs[0]) if fold_to_combs[0] else 1
        paths: list[CPCVPathResult] = []

        # Construct paths by picking 1 combination result for each fold sequentially
        for p_idx in range(num_paths):
            path_equity_chunks: list[np.ndarray] = []
            path_timestamps: list[pa.ChunkedArray] = []
            path_symbols: list[pa.ChunkedArray] = []

            for f_idx in range(n_splits):
                assigned_comb_id = fold_to_combs[f_idx][p_idx % len(fold_to_combs[f_idx])]
                split = splits[assigned_comb_id]
                sim_res = combination_results[assigned_comb_id]

                # Extract portion of test table corresponding to fold f_idx
                test_folds_tuple = split.test_fold_indices
                fold_pos_in_comb = test_folds_tuple.index(f_idx)

                fold_size = split.test_table.num_rows // len(test_folds_tuple)
                fold_start = fold_pos_in_comb * fold_size
                fold_len = fold_size if fold_pos_in_comb < len(test_folds_tuple) - 1 else split.test_table.num_rows - fold_start

                sub_table = split.test_table.slice(fold_start, fold_len)
                sub_eq = sim_res.equity_table["equity"].to_numpy()[fold_start : fold_start + fold_len]

                path_equity_chunks.append(sub_eq)
                path_timestamps.append(sub_table["timestamp"])
                path_symbols.append(sub_table["symbol"])

            cat_timestamps = pa.concat_arrays([chunk.combine_chunks() for chunk in path_timestamps])
            cat_symbols = pa.concat_arrays([chunk.combine_chunks() for chunk in path_symbols])
            cat_raw_equity = np.concatenate(path_equity_chunks)

            # Continuous capital rebasing
            rebased_equity = np.zeros_like(cat_raw_equity, dtype=np.float64)
            curr_capital = initial_capital
            idx_offset = 0

            for eq_arr in path_equity_chunks:
                f_len = len(eq_arr)
                if f_len > 0 and eq_arr[0] > 0:
                    ret_mult = eq_arr / eq_arr[0]
                    rebased_equity[idx_offset : idx_offset + f_len] = curr_capital * ret_mult
                    curr_capital = rebased_equity[idx_offset + f_len - 1]
                idx_offset += f_len

            eq_table = pa.Table.from_arrays(
                [
                    cat_timestamps,
                    cat_symbols,
                    pa.array(rebased_equity, type=pa.float64()),
                    pa.array(rebased_equity - initial_capital, type=pa.float64()),
                ],
                names=["timestamp", "symbol", "equity", "pnl"],
            )

            returns = np.diff(rebased_equity) / rebased_equity[:-1] if len(rebased_equity) > 1 else np.array([])
            std_ret = np.std(returns, ddof=1) if len(returns) > 1 else 0.0
            mean_ret = np.mean(returns) if len(returns) > 0 else 0.0
            sharpe = float((mean_ret / std_ret) * np.sqrt(252)) if std_ret > 1e-12 else 0.0

            peaks = np.maximum.accumulate(rebased_equity)
            drawdowns = (rebased_equity - peaks) / peaks if len(rebased_equity) > 0 else np.array([0.0])
            max_dd = float(np.min(drawdowns)) if len(drawdowns) > 0 else 0.0

            psr = calculate_psr(returns, benchmark_sharpe) if len(returns) >= 30 else 0.0

            paths.append(
                CPCVPathResult(
                    path_id=p_idx,
                    equity_table=eq_table,
                    returns=returns,
                    sharpe_ratio=sharpe,
                    max_drawdown=max_dd,
                    probabilistic_sharpe_ratio=psr,
                )
            )

        return paths


class CPCVValidator(AbstractValidator):
    """Combinatorial Purged Cross-Validation Engine executing N-choose-k out-of-sample backtests."""

    def __init__(
        self,
        n_splits: int = 5,
        k_test_folds: int = 2,
        purge_window: int = 10,
        embargo_window: int = 10,
    ) -> None:
        super().__init__(name="CPCVValidator")
        self.splitter = CPCVSplitter(
            n_splits=n_splits,
            k_test_folds=k_test_folds,
            purge_window=purge_window,
            embargo_window=embargo_window,
        )
        self.reconstructor = CPCVPathReconstructor()

    def validate(self, *args: Any, **kwargs: Any) -> CPCVResult:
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
    ) -> CPCVResult:
        """Execute multi-combination out-of-sample CPCV backtest evaluation & path reconstruction.

        Args:
            table: Input market data PyArrow Table.
            transformers: Feature transformers list.
            strategy: Quantitative strategy instance.
            drag_model: Fee/slippage drag model instance.
            initial_capital: Initial portfolio capital.
            benchmark_sharpe: Target benchmark Sharpe ratio threshold.
            confidence_level: Target statistical significance threshold.
            trials_count: Parameter trial count for DSR calculation.

        Returns:
            CPCVResult container with aggregated path performance metrics.

        Raises:
            ValidationEngineError: If fold simulation or calculation fails.
        """
        try:
            splits = self.splitter.generate_splits(table)
            pipeline = FeaturePipeline(audit_leakage=True)
            simulator = Simulator(initial_capital=initial_capital)

            combination_results: list[SimulationResult] = []

            for split in splits:
                feature_matrix_oos = pipeline.transform(split.test_table, transformers)
                signals_oos = strategy.generate_signals(feature_matrix_oos)
                sim_res_oos = simulator.run_simulation(split.test_table, signals_oos, drag_model)

                combination_results.append(sim_res_oos)

            paths = self.reconstructor.reconstruct_paths(
                table=table,
                splits=splits,
                combination_results=combination_results,
                initial_capital=initial_capital,
                benchmark_sharpe=benchmark_sharpe,
            )

            path_sharpes = np.array([p.sharpe_ratio for p in paths])
            median_sr = float(np.median(path_sharpes)) if len(path_sharpes) > 0 else 0.0
            min_sr = float(np.min(path_sharpes)) if len(path_sharpes) > 0 else 0.0
            max_sr = float(np.max(path_sharpes)) if len(path_sharpes) > 0 else 0.0
            std_sr = float(np.std(path_sharpes, ddof=1)) if len(path_sharpes) > 1 else 0.0

            path_dds = [p.max_drawdown for p in paths]
            overall_max_dd = float(np.min(path_dds)) if len(path_dds) > 0 else 0.0

            all_path_returns = np.concatenate([p.returns for p in paths]) if paths else np.array([])
            dsr = calculate_dsr(all_path_returns, trials_count, benchmark_sharpe) if len(all_path_returns) >= 30 else 0.0
            is_sig = bool(dsr >= confidence_level)

            return CPCVResult(
                n_splits=self.splitter.n_splits,
                k_test_folds=self.splitter.k_test_folds,
                num_combinations=len(splits),
                num_paths=len(paths),
                purge_window=self.splitter.purge_window,
                embargo_window=self.splitter.embargo_window,
                combination_results=combination_results,
                path_results=paths,
                median_sharpe_ratio=median_sr,
                min_sharpe_ratio=min_sr,
                max_sharpe_ratio=max_sr,
                sharpe_ratio_std=std_sr,
                overall_max_drawdown=overall_max_dd,
                deflated_sharpe_ratio=dsr,
                is_statistically_significant=is_sig,
            )

        except (InsufficientDataError, ValueError) as err:
            raise err
        except Exception as err:
            raise ValidationEngineError(f"CPCV validation execution failed: {err}") from err
