"""Data structures and Pydantic models for ATHENA Research Knowledge Engine."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class FindingType(StrEnum):
    """Category classification of a quantitative research finding."""

    FEATURE_IMPORTANCE = "FEATURE_IMPORTANCE"
    PARAMETER_STABILITY = "PARAMETER_STABILITY"
    MARKET_REGIME_EFFECT = "MARKET_REGIME_EFFECT"
    STRATEGY_ALPHA = "STRATEGY_ALPHA"


class Finding(BaseModel):
    """Synthesized quantitative research finding with immutable source provenance."""

    finding_id: str = Field(description="Unique finding identifier (e.g. FND_MOM_01)")
    finding_type: FindingType = Field(description="Classification of research finding")
    claim: str = Field(description="Structured human and machine readable assertion")
    symbol: str = Field(default="BTCUSDT", description="Target asset ticker symbol")
    timeframe: str = Field(default="1m", description="Target time-series timeframe")
    confidence_score: float = Field(default=0.50, ge=0.0, le=1.0, description="Aggregate confidence score C")
    bayes_factor_aggregate: float = Field(default=1.0, gt=0.0, description="Cumulative Bayes factor across experiments")
    source_experiment_ids: list[str] = Field(default_factory=list, description="Immutable source experiment IDs supporting finding")
    contradicting_experiment_ids: list[str] = Field(default_factory=list, description="Contradicting experiment IDs")
    created_at: str = Field(description="ISO timestamp of creation")
    updated_at: str = Field(description="ISO timestamp of last update")


class KnowledgeNode(BaseModel):
    """Entity node in Research Knowledge Graph."""

    node_id: str = Field(description="Unique node identifier (e.g. 'feature:frac_diff_0.4')")
    node_type: str = Field(description="Node category ('feature', 'strategy', 'regime', 'finding', 'experiment')")
    label: str = Field(description="Human readable display label")
    attributes: dict[str, Any] = Field(default_factory=dict, description="Node attribute metadata map")


class KnowledgeEdge(BaseModel):
    """Directed edge relationship in Research Knowledge Graph."""

    source_id: str = Field(description="Source node ID")
    target_id: str = Field(description="Target node ID")
    relation_type: str = Field(description="Relationship type ('USES_FEATURE', 'TESTS_STRATEGY', 'SUPPORTS', 'CONTRADICTS')")
    weight: float = Field(default=1.0, description="Relationship strength weight")


class KnowledgeGraphSummary(BaseModel):
    """Summary metrics of Knowledge Graph topology."""

    total_nodes: int
    total_edges: int
    node_types_count: dict[str, int]
    findings_count: int
    contradictions_count: int
