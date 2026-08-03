"""Permutation Feature Importance Engine for ATHENA v2.

Computes out-of-sample feature importance scores via column permutation,
evaluating metric degradation, standard error, and statistical significance p-values.
"""

import numpy as np
import pyarrow as pa

from athena.config import ExperimentConfig
from athena.features import FEATURE_TRANSFORMER_REGISTRY, FeaturePipeline
from athena.intelligence.feature_importance.base import AbstractFeatureImportance
from athena.intelligence.models import FeatureImportanceResult
from athena.orchestrator import ExperimentOrchestrator
from athena.simulation import LinearSlippageModel, Simulator
from athena.strategy import STRATEGY_REGISTRY


class PermutationImportanceEngine(AbstractFeatureImportance):
    """Out-of-sample Permutation Feature Importance Engine."""

    def __init__(
        self,
        metric_name: str = "sharpe_ratio",
        num_permutations: int = 5,
        seed: int = 42,
    ) -> None:
        self.metric_name = metric_name
        self.num_permutations = num_permutations
        self.seed = seed

    def compute_importance(
        self,
        orchestrator: ExperimentOrchestrator,
        config: ExperimentConfig,
        data_table: pa.Table,
    ) -> FeatureImportanceResult:
        """Compute out-of-sample permutation importance across all generated features.

        Args:
            orchestrator: ExperimentOrchestrator instance.
            config: ExperimentConfig instance.
            data_table: PyArrow market dataset table.

        Returns:
            FeatureImportanceResult root container.
        """
        # 1. Compute Baseline Performance
        baseline_res = orchestrator.run_experiment(config=config, data_table=data_table)
        baseline_metric = float(baseline_res.performance_metrics.get(self.metric_name, 0.0))

        # 2. Extract Feature Pipeline & Transformers
        pipeline = FeaturePipeline(audit_leakage=False)
        transformers = []
        for t_cfg in config.feature_pipeline.transformers:
            t_cls = FEATURE_TRANSFORMER_REGISTRY.get(t_cfg.name)
            transformers.append(t_cls(**t_cfg.parameters))

        feature_matrix = pipeline.transform(data_table, transformers)
        base_table = feature_matrix.table
        feature_names = [c for c in base_table.column_names if c not in data_table.column_names]

        strat_cls = STRATEGY_REGISTRY.get(config.strategy.class_name)
        strategy = strat_cls(**config.strategy.parameters)
        drag_model = LinearSlippageModel()

        rng = np.random.default_rng(self.seed)

        importance_scores: dict[str, float] = {}
        std_errors: dict[str, float] = {}
        p_values: dict[str, float] = {}

        # 3. Permute Each Feature Column
        for feat in feature_names:
            perm_drops: list[float] = []

            for _ in range(self.num_permutations):
                # Create copy of feature table and permute target column
                col_data = base_table[feat].to_numpy()
                permuted_col = rng.permutation(col_data)

                # Reconstruct table with permuted column
                new_cols = []
                for name in base_table.column_names:
                    if name == feat:
                        new_cols.append(pa.array(permuted_col, type=base_table[feat].type))
                    else:
                        new_cols.append(base_table[name])

                perm_table = pa.Table.from_arrays(new_cols, names=base_table.column_names)
                from athena.features.base import FeatureMatrix
                perm_matrix = FeatureMatrix(perm_table)

                # Execute Strategy & Simulation
                signals = strategy.generate_signals(perm_matrix)
                sim = Simulator(initial_capital=config.simulation.initial_capital)
                sim_res = sim.run_simulation(perm_table, signals, drag_model)

                perm_metric = float(getattr(sim_res, self.metric_name, sim_res.sharpe_ratio))
                drop = baseline_metric - perm_metric
                perm_drops.append(drop)

            mean_drop = float(np.mean(perm_drops))
            std_err = float(np.std(perm_drops) / np.sqrt(max(1, len(perm_drops))))
            p_val = float(np.mean(np.array(perm_drops) <= 0.0))

            importance_scores[feat] = mean_drop
            std_errors[feat] = std_err
            p_values[feat] = p_val

        return FeatureImportanceResult(
            metric_name=self.metric_name,
            feature_names=feature_names,
            importance_scores=importance_scores,
            std_errors=std_errors,
            p_values=p_values,
        )
