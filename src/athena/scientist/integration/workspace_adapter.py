"""Workspace Scientist Adapter for AI Research Scientist (ENG-19).

Binds the ResearchReasoningEngine facade to WorkspaceContext.
"""

from pathlib import Path

from athena.catalog.catalog import ExperimentCatalog
from athena.catalog.registry import ExperimentRegistry
from athena.knowledge.engine import KnowledgeEngine
from athena.scientist.reasoning.engine import ResearchReasoningEngine


class WorkspaceScientistAdapter:
    """Adapter initializing ResearchReasoningEngine from workspace root directory."""

    def __init__(self, root_dir: Path | str = ".") -> None:
        self.root_dir = Path(root_dir)
        self.registry_file = self.root_dir / "artifacts" / "catalog" / "registry.json"
        self.registry = ExperimentRegistry(registry_file=self.registry_file)
        self.catalog = ExperimentCatalog(registry=self.registry)

        self.knowledge_dir = self.root_dir / "artifacts" / "knowledge"
        self.knowledge_engine = KnowledgeEngine(
            catalog=self.catalog, artifact_dir=self.knowledge_dir
        )

        import contextlib

        # Build knowledge graph if catalog contains records
        if self.registry.list_records():
            with contextlib.suppress(Exception):
                self.knowledge_engine.build()

        self.engine = ResearchReasoningEngine(
            catalog=self.catalog, knowledge_engine=self.knowledge_engine
        )

    def get_engine(self) -> ResearchReasoningEngine:
        """Return initialized ResearchReasoningEngine instance."""
        return self.engine
