"""ATHENA Level 8 Real Research Campaign Framework."""

from athena.campaign.duplicates import DuplicateExperimentDetector
from athena.campaign.engine import CampaignEngine
from athena.campaign.evidence import BayesianEvidenceAccumulator
from athena.campaign.ledger import CampaignLedger
from athena.campaign.models import (
    CampaignConfig,
    CampaignFailure,
    CampaignRecord,
    CampaignState,
    Hypothesis,
    HypothesisStatus,
    ResearchQuestion,
)
from athena.campaign.notebook import ResearchNotebookGenerator
from athena.campaign.scheduler import CampaignScheduler

__all__ = [
    "CampaignConfig",
    "CampaignFailure",
    "CampaignRecord",
    "CampaignState",
    "Hypothesis",
    "HypothesisStatus",
    "ResearchQuestion",
    "CampaignEngine",
    "CampaignScheduler",
    "BayesianEvidenceAccumulator",
    "DuplicateExperimentDetector",
    "CampaignLedger",
    "ResearchNotebookGenerator",
]
