"""Parameter Sensitivity Sweep Engine for ATHENA v2 Research Intelligence.

Evaluates metric degradation curves, parameter stability scores, and breakdown points
across strategy and transformer hyperparameters.
"""

import numpy as np
import pyarrow as pa

from athena.config import ExperimentConfig
from athena.intelligence.models import SensitivityCurve, SensitivityPoint
from athena.orchestrator import ExperimentOrchestrator


class ParameterSensitivityEngine:
    """Parameter Sensitivity Sweep & Stability Engine."""

    def __init__(self, perturbation_pct: float = 0.20, steps: int = 5) -> None:
        self.perturbation_pct = perturbation_pct
        self.steps = max(3, steps)

    def evaluate_sensitivity(
        self,
        orchestrator: ExperimentOrchestrator,
        config: ExperimentConfig,
        data_table: pa.Table,
        target_param: str = "entry_threshold",
    ) -> SensitivityCurve:
        """Evaluate sensitivity curve for a target strategy hyperparameter.

        Args:
            orchestrator: ExperimentOrchestrator instance.
            config: Baseline ExperimentConfig.
            data_table: PyArrow market dataset table.
            target_param: Name of strategy parameter to sweep.

        Returns:
            SensitivityCurve container with points, stability score, and breakdown point.
        """
        baseline_params = dict(config.strategy.parameters)
        base_val = float(baseline_params.get(target_param, 1.0))

        min_val = base_val * (1.0 - self.perturbation_pct)
        max_val = base_val * (1.0 + self.perturbation_pct)
        sweep_vals = np.linspace(min_val, max_val, self.steps)

        points: list[SensitivityPoint] = []
        breakdown_pt: float | None = None

        for val in sweep_vals:
            val_float = float(val)
            cand_dict = config.model_dump()
            cand_dict["strategy"]["parameters"][target_param] = val_float
            cand_config = ExperimentConfig.model_validate(cand_dict)

            try:
                res = orchestrator.run_experiment(config=cand_config, data_table=data_table)
                sharpe = float(res.performance_metrics.get("sharpe_ratio", 0.0))
                mdd = float(res.performance_metrics.get("max_drawdown", 0.0))
                cagr = float(res.performance_metrics.get("cagr", 0.0))
            except Exception:
                sharpe, mdd, cagr = 0.0, -1.0, 0.0

            if sharpe <= 0.0 and breakdown_pt is None:
                breakdown_pt = val_float

            points.append(
                SensitivityPoint(
                    parameter_value=val_float,
                    metrics={"sharpe_ratio": sharpe, "max_drawdown": mdd, "cagr": cagr},
                )
            )

        # Calculate stability score (inverse normalized variance of Sharpe ratio)
        sharpe_vals = [pt.metrics["sharpe_ratio"] for pt in points]
        std_sharpe = float(np.std(sharpe_vals))
        mean_sharpe = float(np.mean(sharpe_vals))
        cv = std_sharpe / max(abs(mean_sharpe), 1e-6)
        stability_score = float(max(0.0, min(1.0, 1.0 / (1.0 + cv))))

        return SensitivityCurve(
            parameter_name=target_param,
            baseline_value=base_val,
            points=points,
            stability_score=stability_score,
            breakdown_point=breakdown_pt,
        )
