"""Workspace Director Adapter for Autonomous Research Director (ENG-20).

Binds AutonomousResearchDirector facade to WorkspaceContext.
"""

from pathlib import Path

from athena.catalog.catalog import ExperimentCatalog
from athena.catalog.registry import ExperimentRegistry
from athena.director.engine import AutonomousResearchDirector
from athena.knowledge.engine import KnowledgeEngine
from athena.scientist.reasoning.engine import ResearchReasoningEngine


class WorkspaceDirectorAdapter:
    """Adapter initializing AutonomousResearchDirector from workspace root directory."""

    def __init__(self, root_dir: Path | str = ".") -> None:
        self.root_dir = Path(root_dir)
        self.registry_file = self.root_dir / "artifacts" / "catalog" / "registry.json"
        self.registry = ExperimentRegistry(registry_file=self.registry_file)
        self.catalog = ExperimentCatalog(registry=self.registry)

        self.knowledge_dir = self.root_dir / "artifacts" / "knowledge"
        self.knowledge_engine = KnowledgeEngine(
            catalog=self.catalog, artifact_dir=self.knowledge_dir
        )

        self.scientist_engine = ResearchReasoningEngine(
            catalog=self.catalog, knowledge_engine=self.knowledge_engine
        )

        self.director = AutonomousResearchDirector(
            catalog=self.catalog,
            knowledge_engine=self.knowledge_engine,
            scientist_engine=self.scientist_engine,
        )

    def get_director(self) -> AutonomousResearchDirector:
        """Return initialized AutonomousResearchDirector instance."""
        return self.director
