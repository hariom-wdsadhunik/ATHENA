"""Research Prioritizer for Autonomous Research Director (ENG-20).

Calculates Expected Value of Research (EVR) score to rank candidate objectives.
"""

from typing import Any

from athena.catalog.catalog import ExperimentCatalog
from athena.director.models import ResearchObjective
from athena.scientist.reasoning.information_gain import InformationGainEstimator


class ResearchPrioritizer:
    """Calculates EVR score and ranks research objectives."""

    def __init__(self, catalog: ExperimentCatalog) -> None:
        self.catalog = catalog
        self.ig_estimator = InformationGainEstimator()

    def prioritize_objective(
        self,
        objective_id: str,
        title: str,
        target_strategy: str,
        target_symbol: str,
        target_timeframe: str,
        parameter_options: list[Any],
        current_confidence: float = 0.50,
        is_new_regime: bool = False,
    ) -> ResearchObjective:
        """Calculate EVR score and construct a ResearchObjective."""
        existing_records = [
            r
            for r in self.catalog.registry.list_records()
            if r.strategy_name == target_strategy and r.symbol == target_symbol
        ]

        ig_est = self.ig_estimator.estimate_information_gain(
            candidate_id=objective_id,
            strategy_name=target_strategy,
            target_parameter="parameter_space",
            parameter_options=parameter_options,
            historical_evaluations_count=len(existing_records),
        )

        confidence_gap = max(0.01, 1.0 - current_confidence)
        regime_bonus = 1.5 if is_new_regime else 1.0
        estimated_cost = max(1, len(parameter_options))

        # EVR Formula
        evr = (ig_est.evoi_score * ig_est.information_gain_bits * confidence_gap * regime_bonus) / estimated_cost

        return ResearchObjective(
            objective_id=objective_id,
            title=title,
            target_strategy=target_strategy,
            target_symbol=target_symbol,
            target_timeframe=target_timeframe,
            evr_score=round(evr, 4),
            information_gain_bits=ig_est.information_gain_bits,
            confidence_gap=round(confidence_gap, 4),
            estimated_cost_trials=estimated_cost,
            status="PENDING",
        )

    def rank_objectives(self, objectives: list[ResearchObjective]) -> list[ResearchObjective]:
        """Rank objectives by EVR score descending."""
        return sorted(objectives, key=lambda obj: obj.evr_score, reverse=True)
