"""Campaign Scientist Adapter for AI Research Scientist (ENG-19).

Converts zero-hallucination ExperimentProposal instances into Campaign hypotheses.
"""

from athena.campaign.models import Hypothesis
from athena.scientist.models import ExperimentProposal, ResearchPlan


class CampaignScientistAdapter:
    """Adapter bridging AI Research Scientist proposals with Campaign Engine hypotheses."""

    def proposal_to_hypothesis(
        self, proposal: ExperimentProposal, parent_hypothesis_ids: list[str] | None = None
    ) -> Hypothesis:
        """Convert an ExperimentProposal into a Campaign Hypothesis model."""
        return Hypothesis(
            hypothesis_id=proposal.proposal_id,
            parent_question_id="Q_SCIENTIST_AUTO",
            description=proposal.title,
            prior_probability=0.50,
            experiment_config_templates=[dict(proposal.suggested_config)],
            dependent_hypothesis_ids=parent_hypothesis_ids or [],
        )

    def plan_to_hypotheses(self, plan: ResearchPlan) -> list[Hypothesis]:
        """Convert a complete ResearchPlan into an ordered list of Hypotheses."""
        hypotheses: list[Hypothesis] = []
        prev_id: str | None = None

        for prop in plan.hypotheses_proposals:
            parents = [prev_id] if prev_id else []
            hypo = self.proposal_to_hypothesis(prop, parent_hypothesis_ids=parents)
            hypotheses.append(hypo)
            prev_id = hypo.hypothesis_id

        return hypotheses
