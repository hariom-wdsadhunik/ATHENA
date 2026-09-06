"""EvidenceBundle data models for AI Research Scientist (ENG-20 / Task 21.2).

Provides an immutable, typed, bounded, and deterministically serializable view
of ATHENA empirical research evidence for prompt context construction.
"""

import json
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CitationType(StrEnum):
    """Categorization of evidence citation references."""

    DATASET = "dataset"
    FINDING = "finding"
    EXPERIMENT = "experiment"
    CONTRADICTION = "contradiction"
    STRATEGY = "strategy"
    FEATURE = "feature"


class DatasetEvidenceSummary(BaseModel):
    """Grounding summary of a historical research dataset."""

    model_config = ConfigDict(frozen=True)

    citation_id: str = Field(description="Unique citation identifier (e.g. 'CIT-DS-DS_000001')")
    dataset_id: str = Field(description="ATHENA dataset ID")
    symbol: str = Field(description="Target ticker symbol")
    timeframe: str = Field(description="Bar timeframe (e.g. '1m', '1h')")
    dataset_sha256: str = Field(description="SHA-256 integrity hash of raw dataset")
    record_count: int | None = Field(default=None, description="Number of bars/rows")
    start_date: str | None = Field(default=None, description="Start date ISO string")
    end_date: str | None = Field(default=None, description="End date ISO string")


class FindingEvidenceSummary(BaseModel):
    """Grounding summary of a synthesized quantitative research finding."""

    model_config = ConfigDict(frozen=True)

    citation_id: str = Field(description="Unique citation identifier (e.g. 'CIT-FND-FND_001')")
    finding_id: str = Field(description="Unique finding ID")
    finding_type: str = Field(description="Finding category (e.g. 'FEATURE_IMPORTANCE')")
    claim: str = Field(description="Human/machine assertion text")
    symbol: str = Field(description="Target ticker symbol")
    timeframe: str = Field(description="Target timeframe")
    confidence_score: float = Field(ge=0.0, le=1.0, description="Aggregate confidence score")
    source_experiment_ids: list[str] = Field(default_factory=list, description="Supporting experiment IDs")
    contradicting_experiment_ids: list[str] = Field(default_factory=list, description="Contradicting experiment IDs")
    sha256_hash: str = Field(description="Provenance hash of finding input evidence")


class ExperimentEvidenceSummary(BaseModel):
    """Grounding summary of a completed empirical backtest experiment."""

    model_config = ConfigDict(frozen=True)

    citation_id: str = Field(description="Unique citation identifier (e.g. 'CIT-EXP-EXP_000001')")
    experiment_id: str = Field(description="Unique experiment ID")
    strategy_name: str = Field(description="Strategy name")
    symbol: str = Field(description="Target ticker symbol")
    timeframe: str = Field(description="Bar timeframe")
    validation_method: str = Field(description="Validation protocol ('Statistical', 'CPCV', etc.)")
    git_commit_hash: str = Field(description="Source git commit hash")
    dataset_sha256: str = Field(description="Dataset SHA-256 fingerprint")
    config_sha256: str = Field(description="Experiment configuration SHA-256 fingerprint")
    metrics: dict[str, float | None] = Field(
        default_factory=dict,
        description="Calculated metrics map preserving float | None semantics (None = unavailable)",
    )
    strategy_params: dict[str, Any] = Field(default_factory=dict, description="Strategy hyperparameters")
    tags: list[str] = Field(default_factory=list, description="Experiment tags")


class ContradictionEvidenceSummary(BaseModel):
    """Grounding summary of detected conflicting research outcomes."""

    model_config = ConfigDict(frozen=True)

    citation_id: str = Field(description="Unique citation identifier (e.g. 'CIT-CTR-CTR_001')")
    contradiction_id: str = Field(description="Unique contradiction ID")
    strategy_name: str = Field(description="Strategy name exhibiting divergence")
    symbol: str = Field(description="Target ticker symbol")
    timeframe: str = Field(description="Target timeframe")
    experiment_id_a: str = Field(description="First experiment ID (high performance / significant)")
    experiment_id_b: str = Field(description="Second experiment ID (low performance / failure)")
    divergence_cause: str = Field(description="Primary cause ('regime_mismatch', 'sample_size', etc.)")
    explanation: str = Field(description="Detailed explanation of contradiction")
    sharpe_a: float | None = Field(default=None, description="Sharpe ratio of Experiment A")
    sharpe_b: float | None = Field(default=None, description="Sharpe ratio of Experiment B")
    dsr_a: float | None = Field(default=None, description="Deflated Sharpe Ratio of Experiment A")
    dsr_b: float | None = Field(default=None, description="Deflated Sharpe Ratio of Experiment B")


class StrategyEvidenceSummary(BaseModel):
    """Grounding summary of an ATHENA strategy."""

    model_config = ConfigDict(frozen=True)

    citation_id: str = Field(description="Unique citation identifier (e.g. 'CIT-STRAT-MeanReversionStrategy')")
    strategy_name: str = Field(description="Strategy identifier")
    is_registered: bool = Field(description="Whether strategy exists in core STRATEGY_REGISTRY")
    description: str | None = Field(default=None, description="Strategy description")


class FeatureEvidenceSummary(BaseModel):
    """Grounding summary of an ATHENA feature transformer."""

    model_config = ConfigDict(frozen=True)

    citation_id: str = Field(
        description="Unique citation identifier (e.g. 'CIT-FEAT-FractionalDiffTransformer')"
    )
    feature_name: str = Field(description="Feature transformer identifier")
    is_registered: bool = Field(description="Whether feature exists in FEATURE_TRANSFORMER_REGISTRY")
    description: str | None = Field(default=None, description="Feature description")


class EvidenceProvenance(BaseModel):
    """Immutable provenance metadata tracking origin of bundle evidence."""

    model_config = ConfigDict(frozen=True)

    source_system: str = Field(default="ATHENA_RESEARCH_PLATFORM", description="Authoritative origin system")
    retrieval_timestamp_utc: str = Field(description="ISO UTC timestamp of retrieval")
    dataset_sha256_hashes: list[str] = Field(default_factory=list, description="Unique dataset SHA-256 hashes")
    experiment_config_hashes: list[str] = Field(
        default_factory=list, description="Unique experiment config SHA-256 hashes"
    )
    git_commit_hash: str = Field(description="Git commit hash of repository when built")
    total_citations_count: int = Field(ge=0, description="Total number of citations in bundle")


class EvidenceBundleBounds(BaseModel):
    """Configurable limits for bounding EvidenceBundle size and context."""

    model_config = ConfigDict(frozen=True)

    max_findings: int = Field(default=20, ge=1, description="Maximum findings permitted")
    max_experiments: int = Field(default=20, ge=1, description="Maximum experiment records permitted")
    max_contradictions: int = Field(default=10, ge=0, description="Maximum contradictions permitted")
    max_strategies: int = Field(default=10, ge=0, description="Maximum strategy summaries permitted")
    max_features: int = Field(default=20, ge=0, description="Maximum feature summaries permitted")
    max_serialized_bytes: int = Field(
        default=100_000, ge=1_000, description="Maximum total serialized JSON byte length (100KB default)"
    )


class BundleBoundsMetadata(BaseModel):
    """Metadata tracking truncation and bounding compliance."""

    model_config = ConfigDict(frozen=True)

    configured_bounds: EvidenceBundleBounds = Field(description="The bounds configuration applied")
    is_truncated: bool = Field(default=False, description="True if any evidence item was omitted due to bounds")
    omitted_findings_count: int = Field(default=0, ge=0, description="Number of findings omitted")
    omitted_experiments_count: int = Field(default=0, ge=0, description="Number of experiments omitted")
    omitted_contradictions_count: int = Field(default=0, ge=0, description="Number of contradictions omitted")
    omitted_strategies_count: int = Field(default=0, ge=0, description="Number of strategies omitted")
    omitted_features_count: int = Field(default=0, ge=0, description="Number of features omitted")
    truncation_reason: str | None = Field(default=None, description="Explanation of truncation if applied")
    serialized_bytes: int = Field(default=0, ge=0, description="Actual serialized JSON size in bytes")


class EvidenceBundle(BaseModel):
    """Immutable, bounded, deterministically serializable research evidence container."""

    model_config = ConfigDict(frozen=True)

    schema_version: str = Field(default="1.0.0", description="Evidence bundle schema version")
    bundle_id: str = Field(description="Unique bundle identifier (e.g. 'BND_20260907_000001')")
    question: str = Field(description="Research question or query being grounded")
    created_at_utc: str = Field(description="ISO UTC creation timestamp")
    datasets: list[DatasetEvidenceSummary] = Field(default_factory=list, description="Dataset summaries")
    findings: list[FindingEvidenceSummary] = Field(default_factory=list, description="Finding summaries")
    experiments: list[ExperimentEvidenceSummary] = Field(default_factory=list, description="Experiment summaries")
    contradictions: list[ContradictionEvidenceSummary] = Field(
        default_factory=list, description="Contradiction summaries"
    )
    strategies: list[StrategyEvidenceSummary] = Field(default_factory=list, description="Strategy summaries")
    features: list[FeatureEvidenceSummary] = Field(default_factory=list, description="Feature summaries")
    provenance: EvidenceProvenance = Field(description="Provenance and lineage metadata")
    bounds_metadata: BundleBoundsMetadata = Field(description="Bounding and truncation metadata")

    def to_json(self, indent: int | None = None) -> str:
        """Produce deterministic JSON representation with sorted keys."""
        dumped = self.model_dump(mode="json")
        return json.dumps(dumped, indent=indent, sort_keys=True, ensure_ascii=True)

    def get_citation(self, citation_id: str) -> BaseModel | None:
        """Retrieve an evidence summary item by its bundle-local citation ID."""
        for ds in self.datasets:
            if ds.citation_id == citation_id:
                return ds
        for fnd in self.findings:
            if fnd.citation_id == citation_id:
                return fnd
        for exp in self.experiments:
            if exp.citation_id == citation_id:
                return exp
        for ctr in self.contradictions:
            if ctr.citation_id == citation_id:
                return ctr
        for st in self.strategies:
            if st.citation_id == citation_id:
                return st
        for ft in self.features:
            if ft.citation_id == citation_id:
                return ft
        return None

    def list_citations(self) -> list[str]:
        """List all citation IDs present in this bundle in deterministic order."""
        ids: list[str] = []
        for ds in self.datasets:
            ids.append(ds.citation_id)
        for fnd in self.findings:
            ids.append(fnd.citation_id)
        for exp in self.experiments:
            ids.append(exp.citation_id)
        for ctr in self.contradictions:
            ids.append(ctr.citation_id)
        for st in self.strategies:
            ids.append(st.citation_id)
        for ft in self.features:
            ids.append(ft.citation_id)
        return ids
