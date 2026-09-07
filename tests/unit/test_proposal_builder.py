"""Unit tests for ScientistProposalBuilder (ENG-25 / Task 21.7.1).

Verifies fail-closed Scientist -> Proposal conversion, CitationValidator integration,
DatasetService resolution (no DS_000001 fallback), provenance preservation, and security safety.
"""

from pathlib import Path

import pytest

from athena.datasets.models import DatasetMetadata, DatasetValidationResult
from athena.datasets.service import DatasetService
from athena.scientist.evidence.builder import EvidenceBundleBuilder
from athena.scientist.evidence.bundle import (
    EvidenceBundle,
)
from athena.scientist.llm.response import (
    ProposedLLMExperiment,
    ScientistClaim,
    ScientistLLMResponse,
    ScientistResponseStatus,
)
from athena.scientist.proposal.builder import ScientistProposalBuilder
from athena.scientist.proposal.models import ProposalBuildStatus


@pytest.fixture
def mock_dataset_service(tmp_path: Path) -> DatasetService:
    """Fixture providing a DatasetService instance registered with test datasets."""
    ds = DatasetService(base_dir=tmp_path / "datasets")

    # Register BTCUSDT 1m test dataset
    meta_btc = DatasetMetadata(
        dataset_id="DS_100001",
        dataset_name="BTCUSDT_1M_DS100001",
        asset_class="crypto",
        symbol="BTCUSDT",
        timeframe="1m",
        broker="Binance",
        timezone="UTC",
        source_file="raw/btc.csv",
        parquet_file="parquet/btc.parquet",
        sha256="a" * 64,
        rows=1000,
        columns=["timestamp", "open", "high", "low", "close", "volume"],
        start_timestamp="2026-01-01T00:00:00Z",
        end_timestamp="2026-01-02T00:00:00Z",
        imported_at="2026-01-02T01:00:00Z",
        validation_score=100.0,
    )
    val_btc = DatasetValidationResult(
        duplicate_rows=0,
        missing_rows=0,
        invalid_ohlc=0,
        unordered_rows=0,
        missing_values=0,
        health_score=100.0,
    )
    ds.registry.register_dataset(meta_btc, val_btc)

    # Register ETHUSDT 5m test dataset
    meta_eth = DatasetMetadata(
        dataset_id="DS_100002",
        dataset_name="ETHUSDT_5M_DS100002",
        asset_class="crypto",
        symbol="ETHUSDT",
        timeframe="5m",
        broker="Binance",
        timezone="UTC",
        source_file="raw/eth.csv",
        parquet_file="parquet/eth.parquet",
        sha256="b" * 64,
        rows=500,
        columns=["timestamp", "open", "high", "low", "close", "volume"],
        start_timestamp="2026-01-01T00:00:00Z",
        end_timestamp="2026-01-02T00:00:00Z",
        imported_at="2026-01-02T01:00:00Z",
        validation_score=100.0,
    )
    val_eth = DatasetValidationResult(
        duplicate_rows=0,
        missing_rows=0,
        invalid_ohlc=0,
        unordered_rows=0,
        missing_values=0,
        health_score=100.0,
    )
    ds.registry.register_dataset(meta_eth, val_eth)

    return ds


@pytest.fixture
def valid_bundle() -> EvidenceBundle:
    """Fixture providing a valid EvidenceBundle constructed via EvidenceBundleBuilder."""
    builder = EvidenceBundleBuilder()
    return builder.build_bundle(
        question="What strategy performs best in low volatility?",
        strategy_names=["MeanReversionStrategy", "TrendFollowingStrategy"],
        feature_names=["RollingZScoreTransformer", "RSIFeatureTransformer"],
    )


@pytest.fixture
def valid_llm_response(valid_bundle: EvidenceBundle) -> ScientistLLMResponse:
    """Fixture providing a valid ScientistLLMResponse matching valid_bundle."""
    strat_cit = valid_bundle.strategies[0].citation_id
    proposed = ProposedLLMExperiment(
        proposal_title="Test Mean Reversion Z-Score Tuning",
        rationale=f"Evidence {strat_cit} shows Mean Reversion holds in low vol regime.",
        target_strategy="MeanReversionStrategy",
        target_features=["RollingZScoreTransformer"],
        suggested_parameters={"window": 20, "z_threshold": 2.0},
        target_symbol="BTCUSDT",
        target_timeframe="1m",
        citation_ids=[strat_cit],
    )
    return ScientistLLMResponse(
        response_id="RESP_20260907_000001",
        bundle_id=valid_bundle.bundle_id,
        question="What strategy performs best in low volatility?",
        response_status=ScientistResponseStatus.VALID,
        summary_conclusion="Mean Reversion achieves high Sharpe in low volatility regimes.",
        supporting_citation_ids=[strat_cit],
        referenced_strategies=["MeanReversionStrategy"],
        referenced_features=["RollingZScoreTransformer"],
        proposed_experiment=proposed,
    )


# ── Scenario 1: Valid Proposal Construction ───────────────────────────────────


def test_01_valid_proposal_construction(
    mock_dataset_service: DatasetService,
    valid_bundle: EvidenceBundle,
    valid_llm_response: ScientistLLMResponse,
) -> None:
    """Test 01: Valid validated response creates a ValidatedResearchProposal."""
    builder = ScientistProposalBuilder(dataset_service=mock_dataset_service)
    res = builder.build_proposal(response=valid_llm_response, bundle=valid_bundle)

    assert res.is_success is True
    assert res.status == ProposalBuildStatus.SUCCESS
    assert res.proposal is not None
    assert res.proposal.source_response_id == valid_llm_response.response_id
    assert res.proposal.source_bundle_id == valid_bundle.bundle_id
    assert res.proposal.target_dataset_id == "DS_100001"
    assert res.proposal.target_strategy == "MeanReversionStrategy"
    assert res.proposal.target_features == ["RollingZScoreTransformer"]
    assert res.proposal.target_symbol == "BTCUSDT"
    assert res.proposal.target_timeframe == "1m"
    assert res.proposal.supporting_citation_ids == [valid_bundle.strategies[0].citation_id]
    assert res.proposal.experiment_proposal.suggested_config["dataset_id"] == "DS_100001"


# ── Scenarios 2-5: Rejected Non-Valid Response Statuses ───────────────────────


@pytest.mark.parametrize(
    "status, expected_build_status",
    [
        (ScientistResponseStatus.INVALID, ProposalBuildStatus.REJECTED_INVALID_RESPONSE),
        (ScientistResponseStatus.INSUFFICIENT_EVIDENCE, ProposalBuildStatus.REJECTED_INVALID_RESPONSE),
        (ScientistResponseStatus.REFUSED, ProposalBuildStatus.REJECTED_INVALID_RESPONSE),
        (ScientistResponseStatus.UNPARSABLE, ProposalBuildStatus.REJECTED_INVALID_RESPONSE),
    ],
)
def test_02_05_rejected_non_valid_response_statuses(
    mock_dataset_service: DatasetService,
    valid_bundle: EvidenceBundle,
    valid_llm_response: ScientistLLMResponse,
    status: ScientistResponseStatus,
    expected_build_status: ProposalBuildStatus,
) -> None:
    """Test 02-05: Non-VALID response statuses are explicitly rejected."""
    bad_resp = valid_llm_response.model_copy(update={"response_status": status})
    builder = ScientistProposalBuilder(dataset_service=mock_dataset_service)
    res = builder.build_proposal(response=bad_resp, bundle=valid_bundle)

    assert res.is_success is False
    assert res.status == expected_build_status
    assert res.proposal is None
    assert "is not VALID" in res.errors[0]


# ── Scenario 6: Citation Validation Failure Rejection ──────────────────────────


def test_06_citation_validation_failure_rejected(
    mock_dataset_service: DatasetService,
    valid_bundle: EvidenceBundle,
    valid_llm_response: ScientistLLMResponse,
) -> None:
    """Test 06: Citation validator failure causes proposal rejection."""
    # Attach hallucinated citation to claim
    hallucinated_claim = ScientistClaim(
        claim_id="CLM-001",
        statement="False claim",
        claim_type="OBSERVATION",
        citation_ids=["CIT-HALLUCINATED-999"],
    )
    bad_resp = valid_llm_response.model_copy(update={"claims": [hallucinated_claim]})

    builder = ScientistProposalBuilder(dataset_service=mock_dataset_service)
    res = builder.build_proposal(response=bad_resp, bundle=valid_bundle)

    assert res.is_success is False
    assert res.status == ProposalBuildStatus.REJECTED_CITATION_VALIDATION_FAILED
    assert res.proposal is None


# ── Scenario 7: Missing Proposed Experiment Rejection ──────────────────────────


def test_07_missing_proposed_experiment_rejected(
    mock_dataset_service: DatasetService,
    valid_bundle: EvidenceBundle,
    valid_llm_response: ScientistLLMResponse,
) -> None:
    """Test 07: Response missing proposed_experiment is rejected."""
    bad_resp = valid_llm_response.model_copy(update={"proposed_experiment": None})
    builder = ScientistProposalBuilder(dataset_service=mock_dataset_service)
    res = builder.build_proposal(response=bad_resp, bundle=valid_bundle)

    assert res.is_success is False
    assert res.status == ProposalBuildStatus.REJECTED_NO_PROPOSED_EXPERIMENT
    assert res.proposal is None


# ── Scenario 8: Invalid Strategy Reference Rejection ─────────────────────────


def test_08_invalid_strategy_reference_rejected(
    mock_dataset_service: DatasetService,
    valid_bundle: EvidenceBundle,
    valid_llm_response: ScientistLLMResponse,
) -> None:
    """Test 08: Target strategy missing from STRATEGY_REGISTRY is rejected."""
    unregistered_prop = valid_llm_response.proposed_experiment.model_copy(
        update={"target_strategy": "UnregisteredFakeStrategy"}
    )
    bad_resp = valid_llm_response.model_copy(update={"proposed_experiment": unregistered_prop})

    builder = ScientistProposalBuilder(dataset_service=mock_dataset_service)
    res = builder.build_proposal(response=bad_resp, bundle=valid_bundle)

    assert res.is_success is False
    assert res.status == ProposalBuildStatus.REJECTED_INVALID_STRATEGY
    assert res.proposal is None
    assert "UnregisteredFakeStrategy" in res.errors[0]


# ── Scenario 9: Invalid Feature Reference Rejection ──────────────────────────


def test_09_invalid_feature_reference_rejected(
    mock_dataset_service: DatasetService,
    valid_bundle: EvidenceBundle,
    valid_llm_response: ScientistLLMResponse,
) -> None:
    """Test 09: Target feature missing from FEATURE_TRANSFORMER_REGISTRY is rejected."""
    unregistered_prop = valid_llm_response.proposed_experiment.model_copy(
        update={"target_features": ["NonExistentFeatureTransformer"]}
    )
    bad_resp = valid_llm_response.model_copy(update={"proposed_experiment": unregistered_prop})

    builder = ScientistProposalBuilder(dataset_service=mock_dataset_service)
    res = builder.build_proposal(response=bad_resp, bundle=valid_bundle)

    assert res.is_success is False
    assert res.status == ProposalBuildStatus.REJECTED_INVALID_FEATURE
    assert res.proposal is None
    assert "NonExistentFeatureTransformer" in res.errors[0]


# ── Scenario 10: Unregistered Dataset Rejection (No DS_000001 Fallback) ───────


def test_10_unregistered_dataset_rejected(
    mock_dataset_service: DatasetService,
    valid_bundle: EvidenceBundle,
    valid_llm_response: ScientistLLMResponse,
) -> None:
    """Test 10: Unregistered symbol/timeframe is rejected without synthetic fallback."""
    unregistered_prop = valid_llm_response.proposed_experiment.model_copy(
        update={"target_symbol": "UNKNOWN_ASSET", "target_timeframe": "1d"}
    )
    bad_resp = valid_llm_response.model_copy(update={"proposed_experiment": unregistered_prop})

    builder = ScientistProposalBuilder(dataset_service=mock_dataset_service)
    res = builder.build_proposal(response=bad_resp, bundle=valid_bundle)

    assert res.is_success is False
    assert res.status == ProposalBuildStatus.REJECTED_DATASET_UNRESOLVED
    assert res.proposal is None
    assert "No registered dataset found" in res.errors[0]
    assert "DS_000001" not in str(res.errors)


# ── Scenario 11: Ambiguous Dataset Resolution Rejection ───────────────────────


def test_11_ambiguous_dataset_resolution_rejected(
    mock_dataset_service: DatasetService,
    valid_bundle: EvidenceBundle,
    valid_llm_response: ScientistLLMResponse,
) -> None:
    """Test 11: Duplicate/ambiguous dataset matches cause fail-closed rejection."""
    # Register duplicate dataset for BTCUSDT 1m
    dup_meta = DatasetMetadata(
        dataset_id="DS_100003",
        dataset_name="BTCUSDT_1M_DUP",
        asset_class="crypto",
        symbol="BTCUSDT",
        timeframe="1m",
        broker="Coinbase",
        timezone="UTC",
        source_file="raw/btc_dup.csv",
        parquet_file="parquet/btc_dup.parquet",
        sha256="c" * 64,
        rows=1000,
        columns=["timestamp", "open", "high", "low", "close", "volume"],
        start_timestamp="2026-01-01T00:00:00Z",
        end_timestamp="2026-01-02T00:00:00Z",
        imported_at="2026-01-02T01:00:00Z",
        validation_score=100.0,
    )
    dup_val = DatasetValidationResult(
        duplicate_rows=0,
        missing_rows=0,
        invalid_ohlc=0,
        unordered_rows=0,
        missing_values=0,
        health_score=100.0,
    )
    mock_dataset_service.registry.register_dataset(dup_meta, dup_val)

    builder = ScientistProposalBuilder(dataset_service=mock_dataset_service)
    res = builder.build_proposal(response=valid_llm_response, bundle=valid_bundle)

    assert res.is_success is False
    assert res.status == ProposalBuildStatus.REJECTED_DATASET_UNRESOLVED
    assert res.proposal is None
    assert "Ambiguous dataset resolution" in res.errors[0]


# ── Scenario 12: Valid Symbol & Timeframe Resolution ─────────────────────────


def test_12_valid_symbol_timeframe_resolution(
    mock_dataset_service: DatasetService,
    valid_bundle: EvidenceBundle,
    valid_llm_response: ScientistLLMResponse,
) -> None:
    """Test 12: ETHUSDT 5m resolves successfully to DS_100002."""
    eth_prop = valid_llm_response.proposed_experiment.model_copy(
        update={"target_symbol": "ETHUSDT", "target_timeframe": "5m"}
    )
    resp = valid_llm_response.model_copy(update={"proposed_experiment": eth_prop})

    builder = ScientistProposalBuilder(dataset_service=mock_dataset_service)
    res = builder.build_proposal(response=resp, bundle=valid_bundle)

    assert res.is_success is True
    assert res.proposal is not None
    assert res.proposal.target_dataset_id == "DS_100002"
    assert res.proposal.target_symbol == "ETHUSDT"
    assert res.proposal.target_timeframe == "5m"


# ── Scenario 13: Zero DS_000001 Fallback Invariant ───────────────────────────


def test_13_zero_ds_000001_fallback_invariant(
    mock_dataset_service: DatasetService,
    valid_bundle: EvidenceBundle,
    valid_llm_response: ScientistLLMResponse,
) -> None:
    """Test 13: Assert DS_000001 fallback string is never produced on unresolved datasets."""
    unresolved_prop = valid_llm_response.proposed_experiment.model_copy(
        update={"target_symbol": "NONEXISTENT", "target_timeframe": "1h"}
    )
    resp = valid_llm_response.model_copy(update={"proposed_experiment": unresolved_prop})

    builder = ScientistProposalBuilder(dataset_service=mock_dataset_service)
    res = builder.build_proposal(response=resp, bundle=valid_bundle)

    assert res.is_success is False
    assert "DS_000001" not in str(res.model_dump())


# ── Scenarios 14-15: Zero Fabricated Metrics & None Preservation ──────────────


def test_14_15_zero_fabricated_metrics_and_none_preservation(
    mock_dataset_service: DatasetService,
    valid_bundle: EvidenceBundle,
    valid_llm_response: ScientistLLMResponse,
) -> None:
    """Test 14-15: Proposal metrics are not fabricated; None semantics preserved."""
    builder = ScientistProposalBuilder(dataset_service=mock_dataset_service)
    res = builder.build_proposal(response=valid_llm_response, bundle=valid_bundle)

    assert res.is_success is True
    assert res.proposal is not None
    # Confirm proposal object does not invent backtest performance figures
    prop_dict = res.proposal.model_dump()
    assert "sharpe_ratio" not in prop_dict or prop_dict.get("sharpe_ratio") is None


# ── Scenarios 16-19: Provenance & Citation ID Preservation ────────────────────


def test_16_19_provenance_and_citation_preservation(
    mock_dataset_service: DatasetService,
    valid_bundle: EvidenceBundle,
    valid_llm_response: ScientistLLMResponse,
) -> None:
    """Test 16-19: Source response_id, bundle_id, supporting & contradicting citations preserved."""
    strat_cit = valid_bundle.strategies[0].citation_id
    resp_with_cits = valid_llm_response.model_copy(
        update={
            "supporting_citation_ids": [strat_cit],
            "contradicting_citation_ids": [],
        }
    )

    builder = ScientistProposalBuilder(dataset_service=mock_dataset_service)
    res = builder.build_proposal(response=resp_with_cits, bundle=valid_bundle)

    assert res.is_success is True
    assert res.proposal is not None
    assert res.proposal.source_response_id == valid_llm_response.response_id
    assert res.proposal.source_bundle_id == valid_bundle.bundle_id
    assert res.proposal.supporting_citation_ids == [strat_cit]
    assert res.proposal.contradicting_citation_ids == []


# ── Scenarios 20-21: Human Approval Boundary Invariant ────────────────────────


def test_20_21_human_approval_boundary_invariant(
    mock_dataset_service: DatasetService,
    valid_bundle: EvidenceBundle,
    valid_llm_response: ScientistLLMResponse,
) -> None:
    """Test 20-21: ValidatedResearchProposal has no execution methods."""
    builder = ScientistProposalBuilder(dataset_service=mock_dataset_service)
    res = builder.build_proposal(response=valid_llm_response, bundle=valid_bundle)

    assert res.is_success is True
    prop = res.proposal
    assert prop is not None

    # Assert object contains zero campaign execution/dispatch capabilities
    assert not hasattr(prop, "execute")
    assert not hasattr(prop, "dispatch")
    assert not hasattr(prop, "start_campaign")
    assert not hasattr(prop, "submit_campaign")


# ── Scenario 22: Secret Safety Invariant ───────────────────────────────────────


def test_22_secret_safety_key_isolation(
    mock_dataset_service: DatasetService,
    valid_bundle: EvidenceBundle,
    valid_llm_response: ScientistLLMResponse,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test 22: Sensitive API key string is never serialized inside proposal model."""
    fake_key = "nvapi-secret-key-999999"
    monkeypatch.setenv("NVIDIA_API_KEY", fake_key)

    builder = ScientistProposalBuilder(dataset_service=mock_dataset_service)
    res = builder.build_proposal(response=valid_llm_response, bundle=valid_bundle)

    assert res.is_success is True
    dump_str = str(res.model_dump())
    assert fake_key not in dump_str


# ── Scenarios 23-24: Deterministic Proposal ID & Repeated Equivalence ─────────


def test_23_24_deterministic_proposal_id_and_repeated_equivalence(
    mock_dataset_service: DatasetService,
    valid_bundle: EvidenceBundle,
    valid_llm_response: ScientistLLMResponse,
) -> None:
    """Test 23-24: Proposal ID generation is 100% deterministic across repeated runs."""
    builder = ScientistProposalBuilder(dataset_service=mock_dataset_service)

    res1 = builder.build_proposal(response=valid_llm_response, bundle=valid_bundle)
    res2 = builder.build_proposal(response=valid_llm_response, bundle=valid_bundle)

    assert res1.is_success is True and res2.is_success is True
    assert res1.proposal is not None and res2.proposal is not None
    assert res1.proposal.proposal_id == res2.proposal.proposal_id
    assert res1.proposal.experiment_proposal.proposal_id == res2.proposal.experiment_proposal.proposal_id


# ── Scenario 25: Malformed Suggested Parameters Rejection ─────────────────────


def test_25_malformed_suggested_parameters_rejected(
    mock_dataset_service: DatasetService,
    valid_bundle: EvidenceBundle,
    valid_llm_response: ScientistLLMResponse,
) -> None:
    """Test 25: Non-dictionary suggested_parameters payload is safely rejected."""
    bad_prop = valid_llm_response.proposed_experiment.model_copy(
        update={"suggested_parameters": "invalid_string_not_dict"}  # type: ignore[arg-type]
    )
    resp = valid_llm_response.model_copy(update={"proposed_experiment": bad_prop})

    builder = ScientistProposalBuilder(dataset_service=mock_dataset_service)
    res = builder.build_proposal(response=resp, bundle=valid_bundle)

    assert res.is_success is False
    assert res.status == ProposalBuildStatus.REJECTED_MALFORMED_PARAMETERS
    assert res.proposal is None
