"""Autonomous Research Director package for ATHENA v2 — Level 10 / 10.5.

Governs the complete quantitative research lifecycle, compute budgeting, EVR objective prioritization,
multi-hypothesis tracking, state machine transitions, human approval gates, and roadmaps.
"""

from athena.director.allocation.budgeter import ComputeBudgeter
from athena.director.approval.human_gate import ApprovalGateError, HumanApprovalGate
from athena.director.competing.hypotheses_register import CompetingHypothesisManager
from athena.director.engine import AutonomousResearchDirector
from athena.director.fsm import DirectorState, DirectorStateMachine, StateMachineError
from athena.director.integration.workspace_adapter import WorkspaceDirectorAdapter
from athena.director.models import (
    ComputeBudget,
    DirectorStateRecord,
    ResearchObjective,
    ResearchRoadmap,
)
from athena.director.monitoring.engine import SystemMonitorEngine
from athena.director.prioritization.engine import ResearchPrioritizer
from athena.director.roadmap.generator import RoadmapGenerator
from athena.director.scheduler.director_scheduler import DirectorScheduler

__all__ = [
    "ApprovalGateError",
    "AutonomousResearchDirector",
    "ComputeBudget",
    "ComputeBudgeter",
    "CompetingHypothesisManager",
    "DirectorState",
    "DirectorStateMachine",
    "DirectorStateRecord",
    "DirectorScheduler",
    "HumanApprovalGate",
    "ResearchObjective",
    "ResearchPrioritizer",
    "ResearchRoadmap",
    "RoadmapGenerator",
    "StateMachineError",
    "SystemMonitorEngine",
    "WorkspaceDirectorAdapter",
]
