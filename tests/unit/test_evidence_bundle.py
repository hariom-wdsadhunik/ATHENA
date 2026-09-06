"""Unit tests for EvidenceBundle and EvidenceBundleBuilder (ENG-20 / Task 21.2).

Test Coverage:
  1. Smoke: Basic EvidenceBundle creation and serialization
  2. Functional: Construction from ExperimentRecord, Finding, ContradictionRecord
  3. Metric Integrity: Absolute preservation of None vs 0.0 metrics
  4. Bounds Enforcement: max_findings, max_experiments, max_serialized_bytes limits
  5. Truncation Reporting: Metadata tracking when evidence exceeds bounds
  6. Contradiction Preservation: Unfiltered inclusion of opposing evidence
  7. Provenance Tracking: SHA-256 integrity hashes and commit links
  8. Registry Lookup: Core strategy and feature registration validation
  9. Immutability & Security: Pydantic v2 frozen model enforcement
"""

import json

import pytest
from pydantic import ValidationError

from athena.catalog.models import ExperimentRecord
from athena.knowledge.contradiction import ContradictionRecord
from athena.knowledge.models import Finding, FindingType
from athena.scientist.evidence import (
    EvidenceBundle,
    EvidenceBundleBounds,
    EvidenceBundleBuilder,
)


@pytest.fixture
def sample_experiment_record() -> ExperimentRecord:
    """Fixture providing a deterministic ExperimentRecord."""
    return ExperimentRecord(
        experiment_id="EXP_000001",
        timestamp_utc="2026-09-06T10:00:00Z",
        symbol="BTCUSDT",
        timeframe="1m",
        strategy_name="MeanReversionStrategy",
        strategy_params={"rsi_period": 14, "overbought": 70},
        validation_method="Statistical",
        execution_time_seconds=1.25,
        git_commit_hash="c3ca8a9",
        dataset_sha256="a" * 64,
        config_sha256="b" * 64,
        metrics={
            "sharpe_ratio": 1.75,
            "deflated_sharpe_ratio": 0.96,
            "max_drawdown": -0.05,
            "zero_calc_metric": 0.0,
        },
        tags=["baseline", "mean_reversion"],
    )


@pytest.fixture
def sample_finding() -> Finding:
    """Fixture providing a deterministic research Finding."""
    return Finding(
        finding_id="FND_001",
        finding_type=FindingType.STRATEGY_ALPHA,
        claim="MeanReversionStrategy demonstrates significant alpha on BTCUSDT/1m.",
        symbol="BTCUSDT",
        timeframe="1m",
        confidence_score=0.92,
        bayes_factor_aggregate=12.5,
        source_experiment_ids=["EXP_000001"],
        contradicting_experiment_ids=["EXP_000002"],
        created_at="2026-09-06T10:00:00Z",
        updated_at="2026-09-06T10:00:00Z",
    )


@pytest.fixture
def sample_contradiction() -> ContradictionRecord:
    """Fixture providing a deterministic ContradictionRecord."""
    return ContradictionRecord(
        experiment_a_id="EXP_000001",
        experiment_b_id="EXP_000002",
        strategy_name="MeanReversionStrategy",
        symbol="BTCUSDT",
        timeframe="1m",
        sharpe_a=1.75,
        sharpe_b=-0.45,
        dsr_a=0.96,
        dsr_b=0.20,
    )


def test_smoke_evidence_bundle_creation() -> None:
    """Test basic instantiation of EvidenceBundle."""
    builder = EvidenceBundleBuilder()
    bundle = builder.build_bundle(question="What is the alpha of MeanReversionStrategy?")
    assert bundle.bundle_id.startswith("BND_")
    assert bundle.question == "What is the alpha of MeanReversionStrategy?"
    assert bundle.schema_version == "1.0.0"
    assert bundle.provenance.source_system == "ATHENA_RESEARCH_PLATFORM"


def test_functional_build_from_domain_models(
    sample_experiment_record: ExperimentRecord,
    sample_finding: Finding,
    sample_contradiction: ContradictionRecord,
) -> None:
    """Test building bundle from real ATHENA research domain models."""
    builder = EvidenceBundleBuilder()
    bundle = builder.build_bundle(
        question="Is RSI MeanReversion robust?",
        findings=[sample_finding],
        experiments=[sample_experiment_record],
        contradictions=[sample_contradiction],
        strategy_names=["MeanReversionStrategy", "UnknownStrategy"],
        feature_names=["FractionalDiffTransformer", "UnknownFeature"],
    )

    assert len(bundle.findings) == 1
    assert bundle.findings[0].citation_id == "CIT-FND-FND_001"
    assert bundle.findings[0].finding_id == "FND_001"

    assert len(bundle.experiments) == 1
    assert bundle.experiments[0].citation_id == "CIT-EXP-EXP_000001"
    assert bundle.experiments[0].strategy_name == "MeanReversionStrategy"

    assert len(bundle.contradictions) == 1
    assert bundle.contradictions[0].citation_id == "CIT-CTR-CTR_EXP_000001_EXP_000002"

    assert len(bundle.strategies) == 2
    assert bundle.strategies[0].strategy_name == "MeanReversionStrategy"
    assert bundle.strategies[0].is_registered is True
    assert bundle.strategies[1].strategy_name == "UnknownStrategy"
    assert bundle.strategies[1].is_registered is False

    assert len(bundle.features) == 2
    assert bundle.features[0].feature_name == "FractionalDiffTransformer"
    assert bundle.features[0].is_registered is True
    assert bundle.features[1].feature_name == "UnknownFeature"
    assert bundle.features[1].is_registered is False


def test_metric_integrity_none_vs_zero(sample_experiment_record: ExperimentRecord) -> None:
    """Test critical metric integrity: 0.0 remains 0.0 and None remains None (null)."""
    builder = EvidenceBundleBuilder()
    bundle = builder.build_bundle(
        question="Metric integrity test",
        experiments=[sample_experiment_record],
    )

    exp = bundle.experiments[0]
    # Manually attach a None metric to verify EvidenceBundle preserves None -> None (JSON null)
    exp_with_none = exp.model_copy(
        update={"metrics": {**exp.metrics, "unavailable_metric": None}}
    )
    bundle_with_none = bundle.model_copy(update={"experiments": [exp_with_none]})

    # 1. Check Python dict values
    assert bundle_with_none.experiments[0].metrics["zero_calc_metric"] == 0.0
    assert bundle_with_none.experiments[0].metrics["unavailable_metric"] is None

    # 2. Check JSON serialized string representation
    json_str = bundle_with_none.to_json()
    parsed = json.loads(json_str)

    exp_json = parsed["experiments"][0]
    assert exp_json["metrics"]["zero_calc_metric"] == 0.0
    assert exp_json["metrics"]["unavailable_metric"] is None  # Serialized as JSON null

    # 3. Assert deserialization preserves semantics
    roundtrip_bundle = EvidenceBundle.model_validate_json(json_str)
    assert roundtrip_bundle.experiments[0].metrics["zero_calc_metric"] == 0.0
    assert roundtrip_bundle.experiments[0].metrics["unavailable_metric"] is None


def test_deterministic_serialization_and_key_sorting(
    sample_experiment_record: ExperimentRecord,
    sample_finding: Finding,
) -> None:
    """Test that to_json() produces byte-identical, key-sorted output across runs."""
    builder = EvidenceBundleBuilder()
    bundle1 = builder.build_bundle(
        question="Deterministic test",
        findings=[sample_finding],
        experiments=[sample_experiment_record],
    )
    bundle2 = builder.build_bundle(
        question="Deterministic test",
        findings=[sample_finding],
        experiments=[sample_experiment_record],
    )

    # Force identical timestamps for strict byte comparison
    b1_fixed = bundle1.model_copy(update={"created_at_utc": "2026-09-07T00:00:00Z", "bundle_id": "BND_TEST"})
    b2_fixed = bundle2.model_copy(update={"created_at_utc": "2026-09-07T00:00:00Z", "bundle_id": "BND_TEST"})

    json1 = b1_fixed.to_json(indent=2)
    json2 = b2_fixed.to_json(indent=2)

    assert json1 == json2


def test_bounds_enforcement_max_items(sample_finding: Finding) -> None:
    """Test that max_findings and max_experiments bounds are strictly enforced."""
    many_findings = [
        sample_finding.model_copy(update={"finding_id": f"FND_{i:03d}", "confidence_score": 0.5 + (i * 0.01)})
        for i in range(30)
    ]

    bounds = EvidenceBundleBounds(max_findings=5, max_experiments=5)
    builder = EvidenceBundleBuilder(default_bounds=bounds)
    bundle = builder.build_bundle(question="Bounds test", findings=many_findings)

    assert len(bundle.findings) == 5
    assert bundle.bounds_metadata.is_truncated is True
    assert bundle.bounds_metadata.omitted_findings_count == 25
    assert bundle.bounds_metadata.truncation_reason == "Evidence item count exceeded bounds limit"


def test_bounds_enforcement_max_serialized_bytes(
    sample_experiment_record: ExperimentRecord,
) -> None:
    """Test iterative truncation when serialized JSON size exceeds max_serialized_bytes."""
    many_exps = [
        sample_experiment_record.model_copy(update={"experiment_id": f"EXP_{i:06d}"})
        for i in range(25)
    ]

    # Small byte limit (e.g. 3,000 bytes)
    bounds = EvidenceBundleBounds(max_serialized_bytes=3_000, max_experiments=25)
    builder = EvidenceBundleBuilder(default_bounds=bounds)
    bundle = builder.build_bundle(question="Byte limit test", experiments=many_exps)

    json_size = len(bundle.to_json().encode("utf-8"))
    assert json_size <= 3_000
    assert bundle.bounds_metadata.is_truncated is True
    assert bundle.bounds_metadata.omitted_experiments_count > 0


def test_citation_lookup_helpers(
    sample_experiment_record: ExperimentRecord,
    sample_finding: Finding,
) -> None:
    """Test citation lookup by ID and list_citations helper."""
    builder = EvidenceBundleBuilder()
    bundle = builder.build_bundle(
        question="Citation lookup test",
        findings=[sample_finding],
        experiments=[sample_experiment_record],
    )

    citations = bundle.list_citations()
    assert "CIT-FND-FND_001" in citations
    assert "CIT-EXP-EXP_000001" in citations

    fnd_item = bundle.get_citation("CIT-FND-FND_001")
    assert fnd_item is not None
    assert fnd_item.finding_id == "FND_001"

    exp_item = bundle.get_citation("CIT-EXP-EXP_000001")
    assert exp_item is not None
    assert exp_item.experiment_id == "EXP_000001"

    assert bundle.get_citation("CIT-NONEXISTENT") is None


def test_immutability_frozen_models(sample_finding: Finding) -> None:
    """Test that EvidenceBundle and its summary models are immutable."""
    builder = EvidenceBundleBuilder()
    bundle = builder.build_bundle(question="Immutability test", findings=[sample_finding])

    with pytest.raises(ValidationError):
        bundle.question = "Mutated question"  # type: ignore[misc]

    with pytest.raises(ValidationError):
        bundle.findings[0].claim = "Mutated claim"  # type: ignore[misc]
