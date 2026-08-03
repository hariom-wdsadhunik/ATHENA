"""Auto-Hypothesis Generation Framework for ATHENA v2 Research Intelligence.

Extracts factor and feature patterns from top-performing catalog experiments to auto-generate
novel, high-conviction candidate experiment configurations.
"""

from typing import Any

from athena.catalog import ExperimentCatalog
from athena.intelligence.models import GeneratedHypothesis


class HypothesisGenerator:
    """Automated hypothesis generation engine."""

    def generate_hypotheses(
        self,
        catalog: ExperimentCatalog,
        target_symbol: str = "BTC-USDT",
        top_k: int = 3,
    ) -> list[GeneratedHypothesis]:
        """Auto-generate candidate hypotheses from top catalog experiments."""
        top_records = catalog.sort(catalog.filter(symbol=target_symbol), by="sharpe_ratio", ascending=False)[:top_k]

        if not top_records:
            # Fallback default hypothesis
            return [
                GeneratedHypothesis(
                    hypothesis_id="HYP_AUTO_001",
                    target_symbol=target_symbol,
                    strategy_name="MeanReversionStrategy",
                    proposed_transformers=[{"name": "RollingVolatilityTransformer", "parameters": {"window": 15}}],
                    proposed_parameters={"zscore_col": "vol_std_15", "entry_threshold": 1.75},
                    rationale="Baseline mean reversion with 15-period volatility normalization.",
                    expected_information_gain=0.85,
                )
            ]

        hypotheses: list[GeneratedHypothesis] = []
        for i, rec in enumerate(top_records, start=1):
            base_params: dict[str, Any] = dict(rec.strategy_params)
            # Perturb baseline parameter slightly for exploration
            if "entry_threshold" in base_params:
                base_params["entry_threshold"] = round(float(base_params["entry_threshold"]) * 1.1, 2)

            hyp = GeneratedHypothesis(
                hypothesis_id=f"HYP_AUTO_{i:03d}",
                target_symbol=target_symbol,
                strategy_name=rec.strategy_name,
                proposed_transformers=[{"name": "RollingVolatilityTransformer", "parameters": {"window": 20}}],
                proposed_parameters=base_params,
                rationale=f"Exploratory variant derived from top catalog experiment {rec.experiment_id} (Sharpe={rec.metrics.get('sharpe_ratio', 0.0):.2f}).",
                expected_information_gain=float(0.90 - 0.05 * i),
            )
            hypotheses.append(hyp)

        return hypotheses
