"""Unit tests for Structured Scientist LLM Response contract (ENG-21 / Task 21.3).

Test Coverage:
  1. Valid ScientistLLMResponse creation and schema validation
  2. Schema version enforcement (rejection of unsupported '2.0.0' versions)
  3. Machine-readable citation ID tracking and list_all_citations helper
  4. Explicit separation of supporting vs contradicting evidence citations
  5. Distinction between qualitative LLM uncertainty and statistical confidence
  6. Structured MetricClaim verification without automatic empirical promotion
  7. Explicit strategy and feature reference extraction
  8. Proposal separation (ProposedLLMExperiment is distinct from execution)
  9. Deterministic JSON serialization via to_json()
 10. FakeLLMResponseGenerator verifying 8 provider outcome modes
"""

import json

import pytest
from pydantic import ValidationError

from athena.scientist.llm.response import (
    ClaimType,
    MetricClaim,
    ModelUncertainty,
    ProposedLLMExperiment,
    ScientistLLMResponse,
    ScientistResponseStatus,
    UncertaintyLevel,
)


class FakeLLMResponseGenerator:
    """Test helper for simulating 8 distinct LLM response scenarios for Task 21.4 readiness."""

    @staticmethod
    def generate(scenario: str, bundle_id: str = "BND_20260907_001") -> dict[str, object]:
        base = {
            "schema_version": "1.0.0",
            "response_id": "RESP_001",
            "bundle_id": bundle_id,
            "question": "Does MeanReversionStrategy hold on BTCUSDT/1m?",
            "response_status": "VALID",
            "summary_conclusion": "The evidence indicates positive Sharpe ratio but with significant regime divergence.",
            "claims": [
                {
                    "claim_id": "CLM-001",
                    "statement": "MeanReversionStrategy achieves Sharpe of 1.75 on regime A.",
                    "claim_type": "OBSERVATION",
                    "citation_ids": ["CIT-EXP-001"],
                    "model_uncertainty": {
                        "uncertainty_level": "LOW",
                        "qualitative_rationale": "High sample count in regime A.",
                    },
                }
            ],
            "metric_claims": [
                {
                    "metric_name": "sharpe_ratio",
                    "claimed_value": 1.75,
                    "citation_ids": ["CIT-EXP-001"],
                }
            ],
            "supporting_citation_ids": ["CIT-EXP-001"],
            "contradicting_citation_ids": ["CIT-EXP-002"],
            "referenced_strategies": ["MeanReversionStrategy"],
            "referenced_features": ["FractionalDiffTransformer"],
            "proposed_experiment": {
                "proposal_title": "Test MeanReversion under High Volatility",
                "rationale": "Verify if regime mismatch causes Sharpe degradation.",
                "target_strategy": "MeanReversionStrategy",
                "target_features": ["FractionalDiffTransformer"],
                "suggested_parameters": {"rsi_period": 10},
                "target_symbol": "BTCUSDT",
                "target_timeframe": "1m",
                "citation_ids": ["CIT-EXP-001", "CIT-EXP-002"],
            },
            "overall_uncertainty": {
                "uncertainty_level": "MEDIUM",
                "qualitative_rationale": "Contradictory evidence present between EXP-001 and EXP-002.",
            },
        }

        if scenario == "valid":
            return base

        elif scenario == "missing_citation":
            copy = dict(base)
            copy["claims"] = [
                {
                    "claim_id": "CLM-002",
                    "statement": "Claim citing missing evidence",
                    "claim_type": "HYPOTHESIS",
                    "citation_ids": ["CIT-EXP-MISSING-999"],
                }
            ]
            return copy

        elif scenario == "malformed":
            copy = dict(base)
            copy["claims"] = "Not a list of claim objects"  # Invalid type
            return copy

        elif scenario == "invalid_strategy":
            copy = dict(base)
            copy["referenced_strategies"] = ["NonExistentStrategy999"]
            return copy

        elif scenario == "invalid_metric":
            copy = dict(base)
            copy["metric_claims"] = [
                {
                    "metric_name": "sharpe_ratio",
                    "claimed_value": 99.99,  # Fabricated value
                    "citation_ids": ["CIT-EXP-001"],
                }
            ]
            return copy

        elif scenario == "contradiction_omitted":
            copy = dict(base)
            copy["contradicting_citation_ids"] = []  # Omitted contradiction
            return copy

        elif scenario == "empty_response":
            return {
                "schema_version": "1.0.0",
                "response_id": "RESP_EMPTY",
                "bundle_id": bundle_id,
                "question": "Empty question",
                "response_status": "INSUFFICIENT_EVIDENCE",
                "summary_conclusion": "Insufficient evidence provided in bundle.",
            }

        elif scenario == "unsupported_schema":
            copy = dict(base)
            copy["schema_version"] = "2.0.0"
            return copy

        else:
            raise ValueError(f"Unknown test scenario '{scenario}'")


def test_valid_scientist_llm_response_creation() -> None:
    """Test standard construction of ScientistLLMResponse."""
    data = FakeLLMResponseGenerator.generate("valid")
    resp = ScientistLLMResponse.model_validate(data)

    assert resp.schema_version == "1.0.0"
    assert resp.response_id == "RESP_001"
    assert resp.bundle_id == "BND_20260907_001"
    assert resp.response_status == ScientistResponseStatus.VALID
    assert "regime divergence" in resp.summary_conclusion
    assert len(resp.claims) == 1
    assert resp.claims[0].claim_type == ClaimType.OBSERVATION
    assert resp.claims[0].citation_ids == ["CIT-EXP-001"]


def test_schema_version_rejection() -> None:
    """Test that schema versions outside 1.x.x are explicitly rejected."""
    data = FakeLLMResponseGenerator.generate("unsupported_schema")
    with pytest.raises(ValidationError) as excinfo:
        ScientistLLMResponse.model_validate(data)
    assert "Unsupported schema version '2.0.0'" in str(excinfo.value)


def test_citation_tracking_and_list_all_citations() -> None:
    """Test machine-readable citation tracking and list_all_citations helper."""
    data = FakeLLMResponseGenerator.generate("valid")
    resp = ScientistLLMResponse.model_validate(data)

    citations = resp.list_all_citations()
    assert citations == ["CIT-EXP-001", "CIT-EXP-002"]
    assert "CIT-EXP-001" in resp.supporting_citation_ids
    assert "CIT-EXP-002" in resp.contradicting_citation_ids


def test_qualitative_model_uncertainty_isolation() -> None:
    """Test that LLM qualitative uncertainty is clearly separated from statistical confidence."""
    resp = ScientistLLMResponse(
        response_id="RESP_UNC",
        bundle_id="BND_001",
        question="Test uncertainty",
        summary_conclusion="Conclusion with qualitative uncertainty",
        overall_uncertainty=ModelUncertainty(
            uncertainty_level=UncertaintyLevel.HIGH,
            qualitative_rationale="Conflicting empirical sample sizes",
        ),
    )

    assert resp.overall_uncertainty.uncertainty_level == UncertaintyLevel.HIGH
    assert resp.overall_uncertainty.qualitative_rationale == "Conflicting empirical sample sizes"
    # Verify field is named 'overall_uncertainty', not 'statistical_confidence'
    assert not hasattr(resp, "statistical_confidence")


def test_metric_claims_structured_not_authoritative() -> None:
    """Test that MetricClaim instances are structured containers requiring Task 21.4 validation."""
    metric_claim = MetricClaim(
        metric_name="deflated_sharpe_ratio",
        claimed_value=0.96,
        citation_ids=["CIT-EXP-001"],
    )
    assert metric_claim.metric_name == "deflated_sharpe_ratio"
    assert metric_claim.claimed_value == 0.96
    assert metric_claim.citation_ids == ["CIT-EXP-001"]


def test_proposal_separation_from_execution() -> None:
    """Test that ProposedLLMExperiment is a reasoning proposal container separate from execution."""
    prop = ProposedLLMExperiment(
        proposal_title="Explore FracDiff d=0.35",
        rationale="d=0.35 may preserve memory while satisfying stationarity.",
        target_strategy="TrendFollowingStrategy",
        target_features=["FractionalDiffTransformer"],
        suggested_parameters={"d": 0.35},
        target_symbol="BTCUSDT",
        target_timeframe="1m",
        citation_ids=["CIT-EXP-001"],
    )

    assert prop.target_strategy == "TrendFollowingStrategy"
    assert prop.target_features == ["FractionalDiffTransformer"]
    assert prop.suggested_parameters == {"d": 0.35}
    # Verify it does NOT contain campaign execution methods
    assert not hasattr(prop, "dispatch_campaign")


def test_deterministic_serialization_to_json() -> None:
    """Test that to_json() produces key-sorted deterministic JSON string."""
    data = FakeLLMResponseGenerator.generate("valid")
    resp1 = ScientistLLMResponse.model_validate(data)
    resp2 = ScientistLLMResponse.model_validate(data)

    json1 = resp1.to_json(indent=2)
    json2 = resp2.to_json(indent=2)

    assert json1 == json2
    parsed = json.loads(json1)
    assert parsed["response_id"] == "RESP_001"
    assert parsed["schema_version"] == "1.0.0"


def test_immutability_frozen_models() -> None:
    """Test that ScientistLLMResponse and sub-models are immutable."""
    data = FakeLLMResponseGenerator.generate("valid")
    resp = ScientistLLMResponse.model_validate(data)

    with pytest.raises(ValidationError):
        resp.question = "Mutated question"  # type: ignore[misc]

    with pytest.raises(ValidationError):
        resp.claims[0].statement = "Mutated statement"  # type: ignore[misc]


@pytest.mark.parametrize(
    "scenario",
    [
        "valid",
        "missing_citation",
        "malformed",
        "invalid_strategy",
        "invalid_metric",
        "contradiction_omitted",
        "empty_response",
        "unsupported_schema",
    ],
)
def test_fake_llm_response_generator_scenarios(scenario: str) -> None:
    """Test FakeLLMResponseGenerator output across all 8 simulation scenarios."""
    payload = FakeLLMResponseGenerator.generate(scenario)

    if scenario == "malformed" or scenario == "unsupported_schema":
        with pytest.raises(ValidationError):
            ScientistLLMResponse.model_validate(payload)
    else:
        resp = ScientistLLMResponse.model_validate(payload)
        assert isinstance(resp, ScientistLLMResponse)
        if scenario == "empty_response":
            assert resp.response_status == ScientistResponseStatus.INSUFFICIENT_EVIDENCE
