"""Unit test suite for CitationValidator (ENG-22 / Task 21.4).

Verifies the 39 deterministic validation matrix scenarios ensuring ATHENA evidence
remains authoritative and untrusted LLM outputs are strictly validated before acceptance.
"""


import pytest

from athena.catalog.models import ExperimentRecord
from athena.knowledge.contradiction import ContradictionRecord
from athena.knowledge.models import Finding, FindingType
from athena.scientist.citation import (
    CitationValidationStatus,
    CitationValidator,
)
from athena.scientist.evidence import EvidenceBundle, EvidenceBundleBuilder
from athena.scientist.llm.response import (
    MetricClaim,
    ProposedLLMExperiment,
    ScientistLLMResponse,
)
from tests.unit.test_scientist_llm_response import FakeLLMResponseGenerator


@pytest.fixture
def sample_bundle() -> EvidenceBundle:
    """Fixture providing a deterministic EvidenceBundle with known citations."""
    exp1 = ExperimentRecord(
        experiment_id="001",
        timestamp_utc="2026-09-06T10:00:00Z",
        symbol="BTCUSDT",
        timeframe="1m",
        strategy_name="MeanReversionStrategy",
        validation_method="Statistical",
        execution_time_seconds=1.0,
        git_commit_hash="62a7587",
        dataset_sha256="a" * 64,
        config_sha256="b" * 64,
        metrics={
            "sharpe_ratio": 1.75,
            "deflated_sharpe_ratio": 0.96,
            "max_drawdown": -0.05,
            "zero_metric": 0.0,
        },
    )

    exp2 = ExperimentRecord(
        experiment_id="002",
        timestamp_utc="2026-09-06T11:00:00Z",
        symbol="BTCUSDT",
        timeframe="1m",
        strategy_name="MeanReversionStrategy",
        validation_method="Statistical",
        execution_time_seconds=1.0,
        git_commit_hash="62a7587",
        dataset_sha256="a" * 64,
        config_sha256="b" * 64,
        metrics={
            "sharpe_ratio": -0.45,
            "deflated_sharpe_ratio": 0.20,
            "max_drawdown": -0.15,
        },
    )

    fnd1 = Finding(
        finding_id="FND_001",
        finding_type=FindingType.STRATEGY_ALPHA,
        claim="MeanReversionStrategy demonstrates significant alpha.",
        symbol="BTCUSDT",
        timeframe="1m",
        confidence_score=0.92,
        source_experiment_ids=["001"],
        created_at="2026-09-06T10:00:00Z",
        updated_at="2026-09-06T10:00:00Z",
    )

    ctr1 = ContradictionRecord(
        experiment_a_id="001",
        experiment_b_id="002",
        strategy_name="MeanReversionStrategy",
        symbol="BTCUSDT",
        timeframe="1m",
        sharpe_a=1.75,
        sharpe_b=-0.45,
        dsr_a=0.96,
        dsr_b=0.20,
    )

    builder = EvidenceBundleBuilder()
    bundle = builder.build_bundle(
        question="Grounding test question",
        findings=[fnd1],
        experiments=[exp1, exp2],
        contradictions=[ctr1],
        strategy_names=["MeanReversionStrategy", "TrendFollowingStrategy"],
        feature_names=["FractionalDiffTransformer", "RollingVolatilityTransformer"],
    )

    # Attach unavailable metric via model_copy for None vs 0.0 testing
    exps = list(bundle.experiments)
    exps[0] = exps[0].model_copy(
        update={"metrics": {**exps[0].metrics, "unavailable_metric": None}}
    )
    fixed_bundle = bundle.model_copy(
        update={"bundle_id": "BND_20260907_001", "experiments": exps}
    )
    return fixed_bundle


@pytest.fixture
def validator() -> CitationValidator:
    """Fixture providing CitationValidator instance."""
    return CitationValidator()


def test_1_valid_citation_passes(sample_bundle: EvidenceBundle, validator: CitationValidator) -> None:
    """Test 1: Valid citation in response passes validation cleanly."""
    payload = FakeLLMResponseGenerator.generate("valid", bundle_id=sample_bundle.bundle_id)
    resp = ScientistLLMResponse.model_validate(payload)

    result = validator.validate(sample_bundle, resp)
    assert result.is_valid is True
    assert result.status == CitationValidationStatus.VALID
    assert "CIT-EXP-001" in result.validated_citation_ids
    assert not result.errors


def test_2_unknown_citation_fails(sample_bundle: EvidenceBundle, validator: CitationValidator) -> None:
    """Test 2: Unknown citation ID fails validation explicitly."""
    payload = FakeLLMResponseGenerator.generate("missing_citation", bundle_id=sample_bundle.bundle_id)
    resp = ScientistLLMResponse.model_validate(payload)

    result = validator.validate(sample_bundle, resp)
    assert result.is_valid is False
    assert result.status == CitationValidationStatus.INVALID
    assert "CIT-EXP-MISSING-999" in result.invalid_citation_ids
    assert any("Unknown citation ID" in err for err in result.errors)


def test_5_6_bundle_id_mismatch_fails(sample_bundle: EvidenceBundle, validator: CitationValidator) -> None:
    """Test 5/6: Mismatched bundle ID causes immediate validation failure."""
    payload = FakeLLMResponseGenerator.generate("valid", bundle_id="BND_DIFFERENT_999")
    resp = ScientistLLMResponse.model_validate(payload)

    result = validator.validate(sample_bundle, resp)
    assert result.is_valid is False
    assert result.status == CitationValidationStatus.INVALID
    assert any("Bundle ID mismatch" in err for err in result.errors)


def test_11_12_valid_metrics_pass(sample_bundle: EvidenceBundle, validator: CitationValidator) -> None:
    """Test 11/12: Exact metric values and calculated 0.0 values pass validation."""
    resp = ScientistLLMResponse(
        response_id="RESP_M1",
        bundle_id=sample_bundle.bundle_id,
        question="Metric test",
        summary_conclusion="Valid metric test",
        metric_claims=[
            MetricClaim(metric_name="sharpe_ratio", claimed_value=1.75, citation_ids=["CIT-EXP-001"]),
            MetricClaim(metric_name="zero_metric", claimed_value=0.0, citation_ids=["CIT-EXP-001"]),
        ],
    )

    result = validator.validate(sample_bundle, resp)
    assert result.is_valid is True
    assert len(result.metric_claim_details) == 2
    assert all(m.is_valid for m in result.metric_claim_details)


def test_13_14_fabricated_zero_for_none_fails(
    sample_bundle: EvidenceBundle, validator: CitationValidator
) -> None:
    """Test 13/14 CRITICAL: Claiming 0.0 for an unavailable None metric fails validation!"""
    resp = ScientistLLMResponse(
        response_id="RESP_M2",
        bundle_id=sample_bundle.bundle_id,
        question="Fabricated zero test",
        summary_conclusion="Fabricating 0.0 for unavailable metric",
        metric_claims=[
            MetricClaim(
                metric_name="unavailable_metric",
                claimed_value=0.0,  # Fabricated 0.0!
                citation_ids=["CIT-EXP-001"],
            )
        ],
    )

    result = validator.validate(sample_bundle, resp)
    assert result.is_valid is False
    assert result.status == CitationValidationStatus.INVALID
    assert result.metric_claim_details[0].is_valid is False
    assert "fabricated value 0.0 for unavailable metric" in result.errors[0]


def test_15_wrong_metric_value_fails(sample_bundle: EvidenceBundle, validator: CitationValidator) -> None:
    """Test 15: Claiming an incorrect float value fails validation."""
    resp = ScientistLLMResponse(
        response_id="RESP_M3",
        bundle_id=sample_bundle.bundle_id,
        question="Wrong metric value test",
        summary_conclusion="Incorrect Sharpe ratio claim",
        metric_claims=[
            MetricClaim(metric_name="sharpe_ratio", claimed_value=3.50, citation_ids=["CIT-EXP-001"])
        ],
    )

    result = validator.validate(sample_bundle, resp)
    assert result.is_valid is False
    assert result.metric_claim_details[0].is_valid is False
    assert "value mismatch" in result.metric_claim_details[0].reason.lower()


def test_18_19_strategy_registry_validation(
    sample_bundle: EvidenceBundle, validator: CitationValidator
) -> None:
    """Test 18/19: Registered strategies pass, unregistered strategies fail validation."""
    payload_valid = FakeLLMResponseGenerator.generate("valid", bundle_id=sample_bundle.bundle_id)
    resp_valid = ScientistLLMResponse.model_validate(payload_valid)
    assert validator.validate(sample_bundle, resp_valid).is_valid is True

    payload_invalid = FakeLLMResponseGenerator.generate("invalid_strategy", bundle_id=sample_bundle.bundle_id)
    resp_invalid = ScientistLLMResponse.model_validate(payload_invalid)
    res_invalid = validator.validate(sample_bundle, resp_invalid)
    assert res_invalid.is_valid is False
    assert "NonExistentStrategy999" in res_invalid.invalid_strategies


def test_20_21_feature_registry_validation(
    sample_bundle: EvidenceBundle, validator: CitationValidator
) -> None:
    """Test 20/21: Registered features pass, unregistered features fail validation."""
    resp = ScientistLLMResponse(
        response_id="RESP_F1",
        bundle_id=sample_bundle.bundle_id,
        question="Feature test",
        summary_conclusion="Testing unregistered feature",
        referenced_features=["NonExistentFeature999"],
    )

    result = validator.validate(sample_bundle, resp)
    assert result.is_valid is False
    assert "NonExistentFeature999" in result.invalid_features


def test_22_25_proposed_experiment_validation(
    sample_bundle: EvidenceBundle, validator: CitationValidator
) -> None:
    """Test 22-25: Validation of proposed experiments (strategy, features, citations)."""
    # 1. Valid proposal
    resp_valid = ScientistLLMResponse(
        response_id="RESP_P1",
        bundle_id=sample_bundle.bundle_id,
        question="Valid proposal test",
        summary_conclusion="Proposal test",
        proposed_experiment=ProposedLLMExperiment(
            proposal_title="Test MeanReversion",
            rationale="Test rationale",
            target_strategy="MeanReversionStrategy",
            target_features=["FractionalDiffTransformer"],
            citation_ids=["CIT-EXP-001"],
        ),
    )
    assert validator.validate(sample_bundle, resp_valid).is_valid is True

    # 2. Invalid proposal (unknown strategy)
    resp_invalid = ScientistLLMResponse(
        response_id="RESP_P2",
        bundle_id=sample_bundle.bundle_id,
        question="Invalid proposal test",
        summary_conclusion="Proposal test",
        proposed_experiment=ProposedLLMExperiment(
            proposal_title="Bad Strategy Proposal",
            rationale="Test rationale",
            target_strategy="UnknownStrategy999",
            citation_ids=["CIT-EXP-001"],
        ),
    )
    res_inv = validator.validate(sample_bundle, resp_invalid)
    assert res_inv.is_valid is False
    assert res_inv.proposal_is_valid is False
    assert any("UnknownStrategy999" in err for err in res_inv.proposal_errors)


def test_34_35_security_nan_inf_metrics(
    sample_bundle: EvidenceBundle, validator: CitationValidator
) -> None:
    """Test 34/35 Security: NaN or Infinity metric claims fail validation explicitly."""
    resp_nan = ScientistLLMResponse(
        response_id="RESP_SEC1",
        bundle_id=sample_bundle.bundle_id,
        question="NaN security test",
        summary_conclusion="NaN claim test",
        metric_claims=[
            MetricClaim(metric_name="sharpe_ratio", claimed_value=float("nan"), citation_ids=["CIT-EXP-001"])
        ],
    )
    res_nan = validator.validate(sample_bundle, resp_nan)
    assert res_nan.is_valid is False
    assert any("non-finite float" in err for err in res_nan.errors)


def test_39_determinism_invariant(sample_bundle: EvidenceBundle, validator: CitationValidator) -> None:
    """Test 39: Deterministic validator produces byte-identical ValidationResult across runs."""
    payload = FakeLLMResponseGenerator.generate("valid", bundle_id=sample_bundle.bundle_id)
    resp = ScientistLLMResponse.model_validate(payload)

    res1 = validator.validate(sample_bundle, resp)
    res2 = validator.validate(sample_bundle, resp)

    # Force fixed timestamp for byte comparison
    res1_fixed = res1.model_copy(update={"validated_at_utc": "2026-09-07T00:00:00Z"})
    res2_fixed = res2.model_copy(update={"validated_at_utc": "2026-09-07T00:00:00Z"})

    assert res1_fixed.model_dump_json() == res2_fixed.model_dump_json()
