"""Citation engine for AI Research Scientist (ENG-19).

Enforces strict zero-hallucination provenance verification by validating
that every claim inline citation references a registered experiment, finding, or campaign.
"""

import re

from athena.catalog.catalog import ExperimentCatalog
from athena.knowledge.engine import KnowledgeEngine


class UncitedEvidenceError(ValueError):
    """Raised when an empirical claim lacks supporting citations."""


class CitationEngine:
    """Verifies citation references and enforces zero-hallucination compliance."""

    # Matches inline citations such as [EXP_001], [FND_ALPHA_0001], [CMP_MAIN]
    CITATION_PATTERN = re.compile(r"\[([A-Z0-9_\-]+)\]")

    def __init__(
        self,
        catalog: ExperimentCatalog,
        knowledge_engine: KnowledgeEngine | None = None,
    ) -> None:
        self.catalog = catalog
        self.knowledge_engine = knowledge_engine

    def verify_citation(self, citation_id: str) -> bool:
        """Check if citation_id exists in ExperimentCatalog or KnowledgeEngine."""
        # Check catalog experiments
        if self.catalog.registry.get(citation_id) is not None:
            return True

        # Check knowledge findings
        if self.knowledge_engine and self.knowledge_engine._built:
            findings = self.knowledge_engine.get_findings()
            if any(f.finding_id == citation_id for f in findings):
                return True

        return False

    def extract_and_validate_citations(self, text: str) -> tuple[list[str], list[str]]:
        """Extract inline citations from text. Return (valid_citations, invalid_citations)."""
        matches = self.CITATION_PATTERN.findall(text)
        valid: list[str] = []
        invalid: list[str] = []

        for cid in matches:
            if self.verify_citation(cid):
                valid.append(cid)
            else:
                invalid.append(cid)

        return valid, invalid

    def audit_text(self, text: str, strict: bool = False) -> str:
        """Audit Markdown text for valid citations.

        If strict=True and invalid citations are present, raises UncitedEvidenceError.
        """
        valid, invalid = self.extract_and_validate_citations(text)
        if invalid and strict:
            raise UncitedEvidenceError(
                f"Text contains invalid/unregistered citations: {invalid}"
            )
        return text
