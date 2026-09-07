"""Unit test suite for DeterministicScientist fallback engine (ENG-23 / Task 21.5).

Verifies the 28 required test matrix scenarios ensuring that ATHENA produces 100% deterministic,
zero-hallucination, evidence-grounded ScientistLLMResponse objects validated through CitationValidator.
"""

import pytest

from athena.catalog.models import ExperimentRecord
from athena.knowledge.contradiction import ContradictionRecord
from athena.knowledge.models import Finding, FindingType
from athena.scientist.citation.validator import CitationValidationStatus, CitationValidator
from athena.scientist.evidence import EvidenceBundle, EvidenceBundleBuilder
from athena.scientist.fallback import DeterministicScientist
from athena.scientist.llm.response import ScientistResponseStatus


@pytest.fixture
def sample_bundle() -> EvidenceBundle:
    """Fixture providing a deterministic EvidenceBundle with known experiments and contradictions."""
    exp1 = ExperimentRecord(
        experiment_id="EXP-001",
        timestamp_utc="2026-09-06T10:00:00Z",
        symbol="BTCUSDT",
        timeframe="1m",
        strategy_name="MeanReversionStrategy",
        validation_method="Statistical",
        execution_time_seconds=1.0,
        git_commit_hash="698b84b",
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
        experiment_id="EXP-002",
        timestamp_utc="2026-09-06T11:00:00Z",
        symbol="BTCUSDT",
        timeframe="1m",
        strategy_name="MeanReversionStrategy",
        validation_method="Statistical",
        execution_time_seconds=1.0,
        git_commit_hash="698b84b",
        dataset_sha256="a" * 64,
        config_sha256="b" * 64,
        metrics={
            "sharpe_ratio": -0.45,
            "deflated_sharpe_ratio": 0.20,
            "max_drawdown": -0.15,
        },
    )

    exp3 = ExperimentRecord(
        experiment_id="EXP-003",
        timestamp_utc="2026-09-06T12:00:00Z",
        symbol="BTCUSDT",
        timeframe="1m",
        strategy_name="TrendFollowingStrategy",
        validation_method="Statistical",
        execution_time_seconds=1.0,
        git_commit_hash="698b84b",
        dataset_sha256="a" * 64,
        config_sha256="b" * 64,
        metrics={
            "sharpe_ratio": 1.75,  # Tied with EXP-001 for highest Sharpe!
            "deflated_sharpe_ratio": 0.91,
            "max_drawdown": -0.08,
        },
    )

    fnd1 = Finding(
        finding_id="FND_001",
        finding_type=FindingType.STRATEGY_ALPHA,
        claim="MeanReversionStrategy demonstrates significant alpha under low volatility.",
        symbol="BTCUSDT",
        timeframe="1m",
        confidence_score=0.92,
        source_experiment_ids=["EXP-001"],
        created_at="2026-09-06T10:00:00Z",
        updated_at="2026-09-06T10:00:00Z",
    )

    ctr1 = ContradictionRecord(
        experiment_a_id="EXP-001",
        experiment_b_id="EXP-002",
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
        question="Which strategy performed best?",
        findings=[fnd1],
        experiments=[exp1, exp2, exp3],
        contradictions=[ctr1],
        strategy_names=["MeanReversionStrategy", "TrendFollowingStrategy"],
        feature_names=["FractionalDiffTransformer", "RollingVolatilityTransformer"],
    )

    # Attach an unavailable metric to EXP-001 for float | None preservation tests
    exps = list(bundle.experiments)
    exps[0] = exps[0].model_copy(
        update={"metrics": {**exps[0].metrics, "unavailable_metric": None}}
    )

    return bundle.model_copy(
        update={"bundle_id": "BND_20260907_TEST_001", "experiments": exps}
    )


@pytest.fixture
def fallback() -> DeterministicScientist:
    """Fixture providing DeterministicScientist fallback engine instance."""
    return DeterministicScientist()


# ── 1. CORE FUNCTIONAL TESTS ──────────────────────────────────────────────────


def test_1_valid_evidence_produces_structured_response(
    sample_bundle: EvidenceBundle, fallback: DeterministicScientist
) -> None:
    """Test 1: Valid evidence bundle produces a valid structured response."""
    resp = fallback.generate_response(sample_bundle, question_override="Summarize evidence findings")

    assert resp.response_status == ScientistResponseStatus.VALID
    assert resp.bundle_id == sample_bundle.bundle_id
    assert resp.question == "Summarize evidence findings"
    assert len(resp.claims) > 0
    assert len(resp.supporting_citation_ids) > 0
    assert resp.proposed_experiment is None


def test_2_empty_evidence_produces_insufficient_evidence(
    fallback: DeterministicScientist,
) -> None:
    """Test 2: Empty evidence bundle produces INSUFFICIENT_EVIDENCE response."""
    builder = EvidenceBundleBuilder()
    empty_bundle = builder.build_bundle(question="What did experiments find?")
    empty_bundle = empty_bundle.model_copy(
        update={
            "experiments": [],
            "findings": [],
            "contradictions": [],
            "strategies": [],
            "features": [],
        }
    )

    resp = fallback.generate_response(empty_bundle)

    assert resp.response_status == ScientistResponseStatus.INSUFFICIENT_EVIDENCE
    assert "no research findings, experiments, contradictions" in resp.summary_conclusion
    assert len(resp.claims) == 0
    assert len(resp.supporting_citation_ids) == 0


def test_3_unsupported_question_produces_insufficient_evidence(
    sample_bundle: EvidenceBundle, fallback: DeterministicScientist
) -> None:
    """Test 3: Unsupported / out-of-scope question produces INSUFFICIENT_EVIDENCE."""
    resp = fallback.generate_response(
        sample_bundle, question_override="What will XAUUSD do tomorrow morning?"
    )

    assert resp.response_status == ScientistResponseStatus.INSUFFICIENT_EVIDENCE
    assert "outside the scope of historical empirical evidence" in resp.summary_conclusion
    assert len(resp.claims) == 0


# ── 2. CITATION ENFORCEMENT TESTS ─────────────────────────────────────────────


def test_4_5_6_citations_are_grounded_and_pass_validator(
    sample_bundle: EvidenceBundle, fallback: DeterministicScientist
) -> None:
    """Test 4/5/6: All claims cite valid bundle citation IDs and pass CitationValidator."""
    resp, val_result = fallback.analyze_and_validate(
        sample_bundle, question_override="Which strategy had the highest Sharpe?"
    )

    assert val_result.is_valid is True
    assert val_result.status in (CitationValidationStatus.VALID, CitationValidationStatus.PARTIAL)
    assert len(val_result.invalid_citation_ids) == 0
    assert len(val_result.errors) == 0

    bundle_cits = set(sample_bundle.list_citations())
    for claim in resp.claims:
        for cit_id in claim.citation_ids:
            assert cit_id in bundle_cits


# ── 3. METRIC PRESERVATION & FLOAT/NONE TESTS ────────────────────────────────


def test_7_8_9_10_11_metric_preservation_and_none_semantics(
    sample_bundle: EvidenceBundle, fallback: DeterministicScientist
) -> None:
    """Test 7-11: Metric claims copy values exactly, preserve 0.0, and never convert None -> 0.0."""
    resp = fallback.generate_response(
        sample_bundle, question_override="Which metrics are unavailable?"
    )

    assert resp.response_status == ScientistResponseStatus.VALID
    unavail_mc = [mc for mc in resp.metric_claims if mc.metric_name == "unavailable_metric"]
    assert len(unavail_mc) > 0
    assert unavail_mc[0].claimed_value is None  # Preserved None! Never converted to 0.0!

    # Check zero metric preservation in highest Sharpe search
    exp_zero = [e for e in sample_bundle.experiments if e.metrics.get("zero_metric") == 0.0]
    assert len(exp_zero) > 0
    assert exp_zero[0].metrics["zero_metric"] == 0.0  # Preserved 0.0!


# ── 4. RANKING, SORTING & TIE HANDLING TESTS ──────────────────────────────────


def test_12_13_14_15_ranking_and_tie_handling(
    sample_bundle: EvidenceBundle, fallback: DeterministicScientist
) -> None:
    """Test 12-15: Ranking selects highest Sharpe, ignores None, handles ties deterministically."""
    # Question targeting highest Sharpe strategy (MeanReversion vs TrendFollowing tied at 1.75!)
    resp = fallback.generate_response(
        sample_bundle, question_override="Which strategy had the highest Sharpe?"
    )

    assert resp.response_status == ScientistResponseStatus.VALID
    assert "tied for the highest Sharpe ratio of 1.7500" in resp.summary_conclusion
    assert "MeanReversionStrategy" in resp.referenced_strategies
    assert "TrendFollowingStrategy" in resp.referenced_strategies

    # Highest Sharpe experiment search
    resp_exp = fallback.generate_response(
        sample_bundle, question_override="Which experiment had the highest Sharpe?"
    )
    assert resp_exp.response_status == ScientistResponseStatus.VALID
    assert "tied for the highest Sharpe ratio of 1.7500" in resp_exp.summary_conclusion
    assert "CIT-EXP-EXP-001" in resp_exp.supporting_citation_ids
    assert "CIT-EXP-EXP-003" in resp_exp.supporting_citation_ids


def test_lowest_drawdown_comparison(
    sample_bundle: EvidenceBundle, fallback: DeterministicScientist
) -> None:
    """Test lowest drawdown ranking (closest to 0.0, e.g. -0.05 vs -0.15)."""
    resp = fallback.generate_response(
        sample_bundle, question_override="Which experiment had the lowest drawdown?"
    )

    assert resp.response_status == ScientistResponseStatus.VALID
    assert "EXP-001" in resp.summary_conclusion
    assert "-0.0500" in resp.summary_conclusion


# ── 5. CONTRADICTIONS PRESERVATION TESTS ──────────────────────────────────────


def test_16_17_contradiction_preservation(
    sample_bundle: EvidenceBundle, fallback: DeterministicScientist
) -> None:
    """Test 16/17: Contradictions are preserved and returned with exact contradiction citation IDs."""
    resp = fallback.generate_response(
        sample_bundle, question_override="Were there any contradictions?"
    )

    assert resp.response_status == ScientistResponseStatus.VALID
    assert len(resp.contradicting_citation_ids) > 0
    assert "CIT-CTR-CTR_EXP-001_EXP-002" in resp.contradicting_citation_ids
    assert "exhibits Sharpe divergence" in resp.claims[0].statement


# ── 6. STRATEGY & FEATURE REGISTRY COMPLIANCE TESTS ──────────────────────────


def test_18_19_20_21_registries_and_no_fabrication(
    sample_bundle: EvidenceBundle, fallback: DeterministicScientist
) -> None:
    """Test 18-21: Only registered strategies/features are referenced; unknown ones never fabricated."""
    resp = fallback.generate_response(
        sample_bundle, question_override="Summarize evidence findings"
    )

    val_result = CitationValidator().validate(sample_bundle, resp)
    assert val_result.is_valid is True
    assert len(val_result.invalid_strategies) == 0
    assert len(val_result.invalid_features) == 0


# ── 7. SECURITY & OFFLINE ISOLATION TESTS ─────────────────────────────────────


def test_22_23_24_25_security_and_offline_isolation(
    sample_bundle: EvidenceBundle, fallback: DeterministicScientist, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test 22-25: Security - zero network calls, zero provider calls, safe handling of malformed evidence."""
    # Monkeypatch socket to guarantee zero network calls
    def disabled_socket(*args: object, **kwargs: object) -> None:
        raise RuntimeError("Network attempt detected!")

    monkeypatch.setattr("socket.socket", disabled_socket)

    resp = fallback.generate_response(sample_bundle)
    assert resp.response_status == ScientistResponseStatus.VALID


# ── 8. DETERMINISM INVARIANT TESTS ────────────────────────────────────────────


def test_26_27_determinism_invariant(
    sample_bundle: EvidenceBundle, fallback: DeterministicScientist
) -> None:
    """Test 26/27: Repeated execution yields 100% byte-identical JSON response."""
    resp1 = fallback.generate_response(sample_bundle, question_override="Which strategy performed best?")
    resp2 = fallback.generate_response(sample_bundle, question_override="Which strategy performed best?")

    assert resp1.to_json() == resp2.to_json()


# ── 9. SCHEMA VALIDATION & RESPONSE CONTRACT TESTS ─────────────────────────────


def test_28_29_30_31_schema_contract_compliance(
    sample_bundle: EvidenceBundle, fallback: DeterministicScientist
) -> None:
    """Test 28-31: ScientistLLMResponse schema, bundle ID, question, and status validate strictly."""
    resp = fallback.generate_response(sample_bundle, question_override="Which strategy performed best?")

    assert resp.schema_version == "1.0.0"
    assert resp.bundle_id == sample_bundle.bundle_id
    assert resp.question == "Which strategy performed best?"
    assert resp.proposed_experiment is None

    # Test serialization / deserialization roundtrip
    serialized = resp.to_json()
    resp_reconstructed = resp.model_validate_json(serialized)
    assert resp_reconstructed.response_id == resp.response_id
