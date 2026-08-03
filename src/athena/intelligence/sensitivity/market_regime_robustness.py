"""Market Regime & Noise Robustness Engine for ATHENA v2 Research Intelligence."""

import numpy as np
import pyarrow as pa

from athena.config import ExperimentConfig
from athena.data.schemas import OHLCV_PYARROW_SCHEMA
from athena.intelligence.models import RobustnessResult
from athena.orchestrator import ExperimentOrchestrator


class MarketRegimeRobustnessEngine:
    """Probes strategy robustness under synthetic price noise and volatility regime shifts."""

    def __init__(self, noise_std_pct: float = 0.005, seed: int = 42) -> None:
        self.noise_std_pct = noise_std_pct
        self.seed = seed

    def evaluate_robustness(
        self,
        orchestrator: ExperimentOrchestrator,
        config: ExperimentConfig,
        data_table: pa.Table,
    ) -> RobustnessResult:
        """Inject Gaussian noise into price series and evaluate strategy degradation."""
        # 1. Baseline Performance
        baseline_res = orchestrator.run_experiment(config=config, data_table=data_table)
        base_sharpe = float(baseline_res.performance_metrics.get("sharpe_ratio", 0.0))

        # 2. Inject Noise into Closes
        closes = data_table["close"].to_numpy()
        rng = np.random.default_rng(self.seed)
        noise = rng.normal(0, self.noise_std_pct * closes, len(closes))
        stressed_closes = np.maximum(0.01, closes + noise)

        new_cols = []
        for name in data_table.column_names:
            if name == "close":
                new_cols.append(pa.array(stressed_closes, type=pa.float64()))
            else:
                new_cols.append(data_table[name])

        stressed_table = pa.Table.from_arrays(new_cols, schema=OHLCV_PYARROW_SCHEMA)

        # 3. Evaluate Stressed Performance
        stressed_res = orchestrator.run_experiment(config=config, data_table=stressed_table)
        stressed_sharpe = float(stressed_res.performance_metrics.get("sharpe_ratio", 0.0))

        drop_pct = float((base_sharpe - stressed_sharpe) / max(abs(base_sharpe), 1e-6))
        robustness_score = float(max(0.0, min(1.0, 1.0 - max(0.0, drop_pct))))

        notes = [
            f"Baseline Sharpe: {base_sharpe:.4f}",
            f"Stressed Sharpe (Noise={self.noise_std_pct*100:.1f}%): {stressed_sharpe:.4f}",
            f"Degradation: {drop_pct*100:.2f}%",
        ]

        return RobustnessResult(
            baseline_sharpe=base_sharpe,
            stressed_sharpe=stressed_sharpe,
            degradation_pct=drop_pct,
            robustness_score=robustness_score,
            notes=notes,
        )
