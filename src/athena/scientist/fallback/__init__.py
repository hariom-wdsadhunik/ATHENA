"""Deterministic AI Research Scientist fallback package for ATHENA (ENG-23 / Task 21.5).

Provides a zero-LLM, evidence-grounded research reasoning engine that operates
strictly on bounded EvidenceBundle inputs, guaranteeing 100% deterministic, zero-hallucination
responses validated through CitationValidator.
"""

from athena.scientist.fallback.engine import DeterministicScientist

__all__ = [
    "DeterministicScientist",
]
