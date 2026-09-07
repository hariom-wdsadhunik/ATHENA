"""Scientist Proposal Bridge Package (ENG-25 / Task 21.7.1).

Converts validated ScientistLLMResponse instances into strongly typed
ValidatedResearchProposal objects for downstream human approval workflows.
"""

from athena.scientist.proposal.builder import ScientistProposalBuilder
from athena.scientist.proposal.models import (
    ProposalBuildResult,
    ProposalBuildStatus,
    ValidatedResearchProposal,
)

__all__ = [
    "ScientistProposalBuilder",
    "ValidatedResearchProposal",
    "ProposalBuildResult",
    "ProposalBuildStatus",
]
