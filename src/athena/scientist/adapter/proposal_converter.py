"""Proposal Converter for AI Scientist to Autonomous Director (Sprint 2 Task 3 Phase 2C).

Adapts AI Scientist ExperimentProposal models into candidate ResearchObjective specs
and ResearchObjective instances for the Autonomous Director state machine.
"""

from typing import Any

from athena.director.models import ResearchObjective
from athena.scientist.models import ExperimentProposal


class ProposalConverter:
    """Converts AI Scientist proposals into Director research objective contracts."""

    @staticmethod
    def proposal_to_spec(proposal: ExperimentProposal) -> dict[str, Any]:
        """Convert ExperimentProposal into candidate objective spec dictionary."""
        config = proposal.suggested_config or {}
        return {
            "objective_id": proposal.proposal_id,
            "title": proposal.title,
            "target_strategy": config.get("strategy_name", "MeanReversionStrategy"),
            "target_symbol": config.get("symbol", "XAUUSD"),
            "target_timeframe": config.get("timeframe", "M15"),
            "parameter_options": config.get("parameter_options", [10, 20]),
            "total_experiments": config.get("total_experiments", 10),
        }

    @classmethod
    def proposal_to_objective(cls, proposal: ExperimentProposal) -> ResearchObjective:
        """Convert ExperimentProposal directly into a ResearchObjective model."""
        config = proposal.suggested_config or {}
        info_gain = float(proposal.expected_information_gain)
        utility = float(proposal.composite_utility_score)
        evr = round(utility * 1.5 + info_gain * 0.5, 2)
        confidence_gap = round(max(0.05, 1.0 - utility), 2)

        return ResearchObjective(
            objective_id=proposal.proposal_id,
            title=proposal.title,
            target_strategy=config.get("strategy_name", "MeanReversionStrategy"),
            target_symbol=config.get("symbol", "XAUUSD"),
            target_timeframe=config.get("timeframe", "M15"),
            evr_score=evr,
            information_gain_bits=round(info_gain, 2),
            confidence_gap=confidence_gap,
            estimated_cost_trials=int(config.get("total_experiments", 10)),
            status="PENDING",
        )

    @classmethod
    def proposals_to_specs(cls, proposals: list[ExperimentProposal]) -> list[dict[str, Any]]:
        """Convert a list of proposals to candidate objective spec dictionaries."""
        return [cls.proposal_to_spec(p) for p in proposals]
