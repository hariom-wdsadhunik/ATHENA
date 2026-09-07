"""Dependency injection providers for ATHENA Workspace API Server (ENG-16)."""

from pathlib import Path
from typing import Any

from athena.catalog.catalog import ExperimentCatalog
from athena.catalog.duplicates import DuplicateDetectionEngine
from athena.catalog.ranking import ExperimentRankingEngine
from athena.catalog.registry import ExperimentRegistry
from athena.intelligence.discovery.hypothesis_generator import HypothesisGenerator
from athena.intelligence.discovery.leaderboard import ResearchLeaderboard
from athena.intelligence.discovery.recommender import ExperimentRecommender
from athena.intelligence.feature_importance.permutation import PermutationImportanceEngine
from athena.intelligence.sensitivity.market_regime_robustness import MarketRegimeRobustnessEngine
from athena.intelligence.sensitivity.parameter_sensitivity import ParameterSensitivityEngine
from athena.reporting.engine import ResearchReportEngine
from athena.storage.repository import StorageRepository


class WorkspaceContext:
    """Singleton context container holding initialized Level 7 and 7.5 engines."""

    def __init__(self, root_dir: Path | str = ".") -> None:
        self.root_dir = Path(root_dir)
        self.registry_file = self.root_dir / "artifacts" / "catalog" / "registry.json"
        self.registry = ExperimentRegistry(registry_file=self.registry_file)
        self.catalog = ExperimentCatalog(registry=self.registry)

        from athena.research.execution import ResearchExecutionEngine

        self.research_engine = ResearchExecutionEngine(root_dir=self.root_dir)
        self.storage = StorageRepository()
        self.reporter = ResearchReportEngine()
        self.ranking_engine = ExperimentRankingEngine()
        self.duplicate_engine = DuplicateDetectionEngine()
        self.leaderboard = ResearchLeaderboard()
        self.importance_engine = PermutationImportanceEngine()
        self.sensitivity_engine = ParameterSensitivityEngine()
        self.robustness_engine = MarketRegimeRobustnessEngine()
        self.hypothesis_generator = HypothesisGenerator()
        self.recommender = ExperimentRecommender()
        self._director: Any = None
        self._scientist_service: Any = None

    def get_director(self) -> Any:
        """Get or initialize workspace AutonomousResearchDirector singleton."""
        if self._director is None:
            from athena.director.integration.workspace_adapter import WorkspaceDirectorAdapter

            adapter = WorkspaceDirectorAdapter(root_dir=self.root_dir)
            self._director = adapter.get_director()
            self._director.execution_engine = self.research_engine
            self.research_engine.director = self._director
        return self._director

    def get_scientist_service(self) -> Any:
        """Get or initialize workspace ScientistWorkspaceService singleton."""
        if self._scientist_service is None:
            from athena.scientist.service import ScientistWorkspaceService

            director = self.get_director()
            self._scientist_service = ScientistWorkspaceService(
                catalog=self.catalog,
                dataset_service=self.research_engine.dataset_service,
                approval_gate=director.approval_gate,
            )
        return self._scientist_service

    def reload(self) -> None:
        """Reload catalog from registry file."""
        self.registry = ExperimentRegistry(registry_file=self.registry_file)
        self.catalog = ExperimentCatalog(registry=self.registry)
        self._director = None
        self._scientist_service = None


_GLOBAL_CONTEXT: WorkspaceContext | None = None


def get_workspace_context(root_dir: Path | str = ".") -> WorkspaceContext:
    """Get or initialize global workspace context."""
    global _GLOBAL_CONTEXT
    if _GLOBAL_CONTEXT is None:
        _GLOBAL_CONTEXT = WorkspaceContext(root_dir=root_dir)
    return _GLOBAL_CONTEXT


def reset_workspace_context() -> None:
    """Reset global workspace context (useful in unit testing)."""
    global _GLOBAL_CONTEXT
    _GLOBAL_CONTEXT = None
