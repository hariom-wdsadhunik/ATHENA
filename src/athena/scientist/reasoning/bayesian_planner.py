"""Bayesian Research Planner for AI Research Scientist (ENG-19).

Constructs optimal campaign hypothesis queues by maximizing Expected Value of Information (EVOI)
and topological campaign dependencies.
"""

from datetime import UTC, datetime
from typing import Any

from athena.scientist.models import ExperimentProposal, ResearchPlan
from athena.scientist.reasoning.information_gain import InformationGainEstimator


class BayesianResearchPlanner:
    """Constructs optimal Bayesian campaign research plans."""

    def __init__(self) -> None:
        self.ig_estimator = InformationGainEstimator()

    def create_plan(
        self,
        campaign_name: str,
        target_strategy: str,
        target_symbol: str,
        target_timeframe: str,
        parameter_space: dict[str, list[Any]],
        existing_trial_count: int = 0,
    ) -> ResearchPlan:
        """Construct a topological ResearchPlan containing ordered ExperimentProposals."""
        proposals: list[ExperimentProposal] = []
        total_ig = 0.0

        for param_name, options in parameter_space.items():
            ig_est = self.ig_estimator.estimate_information_gain(
                candidate_id=f"PROP_{target_strategy}_{param_name}",
                strategy_name=target_strategy,
                target_parameter=param_name,
                parameter_options=options,
                historical_evaluations_count=existing_trial_count,
            )

            total_ig += ig_est.information_gain_bits

            # Build zero-hallucination proposal payload
            default_val = options[0] if options else 20
            suggested_config: dict[str, Any] = {
                "experiment_id": f"EXP_{target_strategy.upper()}_{param_name.upper()}_OPT",
                "strategy_name": target_strategy,
                "symbol": target_symbol,
                "timeframe": target_timeframe,
                "strategy_params": {param_name: default_val},
                "validation_method": "walk_forward",
            }

            prop = ExperimentProposal(
                proposal_id=f"PROP_{target_strategy}_{param_name}",
                title=f"Optimize {param_name} for {target_strategy} on {target_symbol}/{target_timeframe}",
                rationale=(
                    f"Parameter space '{param_name}' has high prior uncertainty "
                    f"(IG={ig_est.information_gain_bits:.2f} bits, EVOI={ig_est.evoi_score:.2f})."
                ),
                suggested_config=suggested_config,
                expected_information_gain=ig_est.information_gain_bits,
                composite_utility_score=ig_est.evoi_score,
                citations=[],
            )
            proposals.append(prop)

        # Sort proposals by composite utility score descending
        proposals.sort(key=lambda p: p.composite_utility_score, reverse=True)

        now = datetime.now(tz=UTC).isoformat()
        return ResearchPlan(
            plan_id=f"PLAN_{target_strategy}_{datetime.now(tz=UTC).strftime('%Y%m%d_%H%M%S')}",
            campaign_name=campaign_name,
            target_strategy=target_strategy,
            hypotheses_proposals=proposals,
            expected_total_information_gain=round(total_ig, 4),
            created_at=now,
        )
