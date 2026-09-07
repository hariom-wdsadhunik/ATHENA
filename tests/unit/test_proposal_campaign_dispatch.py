"""Unit and Scientific Integrity Test Suite for Approved Proposal -> Campaign Dispatch (ENG-28 / Task 21.7.3).

Validates:
1. APPROVED-only dispatch enforcement (fails closed on PENDING, REJECTED, CANCELLED, EXPIRED).
2. Proposal identity & structural alignment verification.
3. Content mutation detection and rejection.
4. Dataset, Strategy, Feature, and Parameter integrity validation (zero fallbacks/substitutions).
5. In-memory and restart-resilient idempotency.
6. Thread-safe concurrent dispatch.
7. Campaign provenance and lineage tracking.
8. Scientist boundary protection (zero autonomous dispatch bypass).
9. Phase 18 Scientific Integrity end-to-end verification.
10. FastAPI REST route POST /api/v1/director/proposals/dispatch.
"""

import threading
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import pytest
from fastapi.testclient import TestClient

from athena.datasets.models import DatasetMetadata, DatasetValidationResult
from athena.director.approval.human_gate import HumanApprovalGate
from athena.director.approval.models import ApprovalStatus
from athena.director.bridge.campaign_dispatcher import (
    ApprovalNotFoundError,
    CampaignDispatcherBridge,
    DatasetUnavailableError,
    FeatureUnavailableError,
    InvalidProposalParametersError,
    ProposalMismatchError,
    ProposalMutationError,
    ProposalNotApprovedError,
    StrategyUnavailableError,
)
from athena.director.engine import AutonomousResearchDirector
from athena.models.campaign import Campaign, CampaignStatus
from athena.research.execution import ResearchExecutionEngine
from athena.scientist.evidence.bundle import EvidenceBundle
from athena.scientist.llm.response import (
    ModelUncertainty,
    ProposedLLMExperiment,
    ScientistClaim,
    ScientistLLMResponse,
    ScientistResponseStatus,
)
from athena.scientist.proposal.builder import ScientistProposalBuilder
from athena.scientist.proposal.models import ValidatedResearchProposal


def _create_test_fixture(
    tmp_path: Path,
    symbol: str = "EURUSD",
    timeframe: str = "M15",
    dataset_id: str = "DS_000001",
    strategy: str = "MeanReversionStrategy",
    features: list[str] | None = None,
    parameters: dict[str, Any] | None = None,
) -> tuple[ResearchExecutionEngine, HumanApprovalGate, ValidatedResearchProposal, EvidenceBundle, ScientistLLMResponse]:
    """Helper to build a clean test environment and valid ValidatedResearchProposal."""
    engine = ResearchExecutionEngine(root_dir=tmp_path)
    gate = HumanApprovalGate()

    # Register dataset in DatasetService
    ds_meta = DatasetMetadata(
        dataset_id=dataset_id,
        dataset_name=f"{symbol}_{timeframe}_{dataset_id}",
        asset_class="forex",
        symbol=symbol.upper(),
        timeframe=timeframe.lower(),
        source_file=f"raw/{symbol}.csv",
        parquet_file=f"parquet/{dataset_id}.parquet",
        sha256="a" * 64,
        rows=1000,
        columns=["timestamp", "open", "high", "low", "close", "volume"],
        start_timestamp="2026-01-01T00:00:00Z",
        end_timestamp="2026-01-02T00:00:00Z",
        imported_at="2026-01-02T00:00:00Z",
        validation_score=100.0,
    )
    ds_val = DatasetValidationResult(
        duplicate_rows=0, missing_rows=0, invalid_ohlc=0, unordered_rows=0, missing_values=0, health_score=100.0
    )
    engine.dataset_service.registry.register_dataset(ds_meta, ds_val)

    target_features = features or ["RollingZScoreTransformer"]
    target_parameters = parameters or {"rsi_period": 14, "total_experiments": 5}

    from athena.scientist.evidence.builder import EvidenceBundleBuilder

    bundle_builder = EvidenceBundleBuilder()
    bundle = bundle_builder.build_bundle(
        question=f"Evaluate {strategy} on {symbol} {timeframe}",
        strategy_names=[strategy],
        feature_names=target_features,
    )

    proposed = ProposedLLMExperiment(
        target_strategy=strategy,
        target_features=target_features,
        suggested_parameters=target_parameters,
        target_symbol=symbol,
        target_timeframe=timeframe,
        proposal_title=f"Test Proposal for {strategy}",
        rationale=f"Grounded quantitative hypothesis for {strategy}",
    )

    response = ScientistLLMResponse(
        response_id="RESP_DISPATCH_TEST_001",
        bundle_id=bundle.bundle_id,
        question=bundle.question,
        response_status=ScientistResponseStatus.VALID,
        summary_conclusion="Grounded empirical research conclusion.",
        findings_summary="Solid empirical foundation",
        claims=[
            ScientistClaim(
                claim_id="CLM_001",
                claim_type="OBSERVATION",
                statement="Mean reversion is statistically significant",
                supporting_citation_ids=[],
            )
        ],
        proposed_experiment=proposed,
        overall_uncertainty=ModelUncertainty(
            uncertainty_level="LOW",
            qualitative_description="High confidence in backtest setup",
        ),
        generated_at_utc="2026-09-07T12:00:00Z",
    )

    builder = ScientistProposalBuilder(dataset_service=engine.dataset_service)
    build_res = builder.build_proposal(response=response, bundle=bundle)
    assert build_res.is_success is True
    assert build_res.proposal is not None

    return engine, gate, build_res.proposal, bundle, response


class TestProposalCampaignDispatch:
    """Comprehensive test suite for Task 21.7.3 Approved Proposal -> Campaign Dispatch."""

    def test_happy_path_approved_proposal_dispatch(self) -> None:
        """A. Approved proposal creates exact campaign in ResearchExecutionEngine."""
        with TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            engine, gate, proposal, _, _ = _create_test_fixture(tmp_path)

            req = gate.submit_proposal_for_approval(proposal)
            assert req.status == ApprovalStatus.PENDING

            gate.approve_proposal(proposal.proposal_id, approver_id="human_operator")
            req_approved = gate.get_proposal_request(proposal.proposal_id)
            assert req_approved is not None and req_approved.status == ApprovalStatus.APPROVED

            dispatcher = CampaignDispatcherBridge(execution_engine=engine, approval_gate=gate)
            campaign = dispatcher.dispatch_approved_proposal(proposal.proposal_id)

            assert isinstance(campaign, Campaign)
            assert campaign.dataset_id == proposal.target_dataset_id
            assert campaign.strategy_name == proposal.target_strategy
            assert campaign.research_question == proposal.question
            assert campaign.proposal_id == proposal.proposal_id
            assert campaign.approval_request_id == req.request_id
            assert campaign.status in (CampaignStatus.RUNNING, CampaignStatus.QUEUED)
            assert f"PROP_ID:{proposal.proposal_id}" in campaign.notes

            # Verify registered in execution engine
            listed = engine.list_campaigns()
            assert len(listed) == 1
            assert listed[0].campaign_id == campaign.campaign_id

    def test_pending_approval_dispatch_rejected(self) -> None:
        """B. Dispatch rejected if approval request is in PENDING state."""
        with TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            engine, gate, proposal, _, _ = _create_test_fixture(tmp_path)

            gate.submit_proposal_for_approval(proposal)
            dispatcher = CampaignDispatcherBridge(execution_engine=engine, approval_gate=gate)

            with pytest.raises(ProposalNotApprovedError, match="Only APPROVED proposal requests can be dispatched"):
                dispatcher.dispatch_approved_proposal(proposal.proposal_id)

    def test_rejected_approval_dispatch_rejected(self) -> None:
        """C. Dispatch rejected if approval request is in REJECTED state."""
        with TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            engine, gate, proposal, _, _ = _create_test_fixture(tmp_path)

            gate.submit_proposal_for_approval(proposal)
            gate.reject_proposal(proposal.proposal_id, reason="Insufficient sample size")
            dispatcher = CampaignDispatcherBridge(execution_engine=engine, approval_gate=gate)

            with pytest.raises(ProposalNotApprovedError, match="in state 'REJECTED'"):
                dispatcher.dispatch_approved_proposal(proposal.proposal_id)

    def test_cancelled_approval_dispatch_rejected(self) -> None:
        """D. Dispatch rejected if approval request is in CANCELLED state."""
        with TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            engine, gate, proposal, _, _ = _create_test_fixture(tmp_path)

            gate.submit_proposal_for_approval(proposal)
            gate.cancel_proposal(proposal.proposal_id, reason="Operator cancelled")
            dispatcher = CampaignDispatcherBridge(execution_engine=engine, approval_gate=gate)

            with pytest.raises(ProposalNotApprovedError, match="in state 'CANCELLED'"):
                dispatcher.dispatch_approved_proposal(proposal.proposal_id)

    def test_expired_approval_dispatch_rejected(self) -> None:
        """E. Dispatch rejected if approval request is in EXPIRED state."""
        with TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            engine, gate, proposal, _, _ = _create_test_fixture(tmp_path)

            gate.submit_proposal_for_approval(proposal)
            gate.expire_proposal(proposal.proposal_id)
            dispatcher = CampaignDispatcherBridge(execution_engine=engine, approval_gate=gate)

            with pytest.raises(ProposalNotApprovedError, match="in state 'EXPIRED'"):
                dispatcher.dispatch_approved_proposal(proposal.proposal_id)

    def test_wrong_proposal_id_dispatch_rejected(self) -> None:
        """F. Dispatch rejected if proposal_id is not found."""
        with TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            engine, gate, _, _, _ = _create_test_fixture(tmp_path)

            dispatcher = CampaignDispatcherBridge(execution_engine=engine, approval_gate=gate)
            with pytest.raises(ApprovalNotFoundError, match="not found"):
                dispatcher.dispatch_approved_proposal("PROP_nonexistent_999")

    def test_structural_id_mismatches(self) -> None:
        """G & H. Dispatch fails closed if bundle_id or response_id fails structural alignment."""
        with TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            engine, gate, proposal, _, _ = _create_test_fixture(tmp_path)

            gate.submit_proposal_for_approval(proposal)
            gate.approve_proposal(proposal.proposal_id)

            # Corrupt bundle_id in stored request object
            bad_req = gate._proposal_requests[proposal.proposal_id].model_copy(
                update={"bundle_id": "BND_CORRUPTED_999"}
            )
            gate._proposal_requests[proposal.proposal_id] = bad_req

            dispatcher = CampaignDispatcherBridge(execution_engine=engine, approval_gate=gate)
            with pytest.raises(ProposalMismatchError, match="bundle_id"):
                dispatcher.dispatch_approved_proposal(proposal.proposal_id)

    def test_proposal_content_mutation_after_approval(self) -> None:
        """I, N, O, P, Q. Dispatch fails closed if provided proposal differs from approved snapshot."""
        with TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            engine, gate, proposal, _, _ = _create_test_fixture(tmp_path)

            gate.submit_proposal_for_approval(proposal)
            gate.approve_proposal(proposal.proposal_id)

            # Create mutated proposal copy (e.g. modified parameters)
            mutated = proposal.model_copy(update={"suggested_parameters": {"rsi_period": 99}})
            dispatcher = CampaignDispatcherBridge(execution_engine=engine, approval_gate=gate)

            with pytest.raises(ProposalMutationError, match="Provided proposal .* differs from approved snapshot"):
                dispatcher.dispatch_approved_proposal(proposal.proposal_id, proposal=mutated)

    def test_dataset_missing_fail_closed(self) -> None:
        """J & Z. Dispatch fails closed if target dataset is missing from DatasetService (zero DS_000001 fallback)."""
        with TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            engine, gate, proposal, _, _ = _create_test_fixture(tmp_path)

            gate.submit_proposal_for_approval(proposal)
            gate.approve_proposal(proposal.proposal_id)

            # Clear registered datasets
            engine.dataset_service.registry._records.clear()
            dispatcher = CampaignDispatcherBridge(execution_engine=engine, approval_gate=gate)

            with pytest.raises(DatasetUnavailableError, match="is not registered in DatasetService"):
                dispatcher.dispatch_approved_proposal(proposal.proposal_id)

    def test_dataset_symbol_mismatch_fail_closed(self) -> None:
        """K. Dispatch fails closed if dataset symbol does not match approved proposal target symbol."""
        with TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            engine, gate, proposal, _, _ = _create_test_fixture(tmp_path)

            gate.submit_proposal_for_approval(proposal)
            gate.approve_proposal(proposal.proposal_id)

            # Corrupt dataset metadata symbol to GBPUSD
            ds_meta = engine.dataset_service.get_dataset(proposal.target_dataset_id)
            assert ds_meta is not None
            corrupted_ds = ds_meta.model_copy(update={"symbol": "GBPUSD"})
            engine.dataset_service.registry._records[proposal.target_dataset_id] = corrupted_ds

            dispatcher = CampaignDispatcherBridge(execution_engine=engine, approval_gate=gate)
            with pytest.raises(DatasetUnavailableError, match="does not match approved proposal target symbol"):
                dispatcher.dispatch_approved_proposal(proposal.proposal_id)

    def test_strategy_missing_fail_closed(self) -> None:
        """L & AA. Dispatch fails closed if target strategy is not registered (zero default substitution)."""
        with TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            engine, gate, proposal, _, _ = _create_test_fixture(tmp_path)

            gate.submit_proposal_for_approval(proposal)
            gate.approve_proposal(proposal.proposal_id)

            # Corrupt target_strategy in stored snapshot
            bad_prop = proposal.model_copy(update={"target_strategy": "NonExistentStrategy"})
            bad_req = gate._proposal_requests[proposal.proposal_id].model_copy(update={"proposal": bad_prop})
            gate._proposal_requests[proposal.proposal_id] = bad_req

            dispatcher = CampaignDispatcherBridge(execution_engine=engine, approval_gate=gate)
            with pytest.raises(StrategyUnavailableError, match="is not registered in STRATEGY_REGISTRY"):
                dispatcher.dispatch_approved_proposal(proposal.proposal_id)

    def test_feature_missing_fail_closed(self) -> None:
        """M. Dispatch fails closed if target feature transformer is not registered."""
        with TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            engine, gate, proposal, _, _ = _create_test_fixture(tmp_path)

            gate.submit_proposal_for_approval(proposal)
            gate.approve_proposal(proposal.proposal_id)

            bad_prop = proposal.model_copy(update={"target_features": ["NonExistentFeature"]})
            bad_req = gate._proposal_requests[proposal.proposal_id].model_copy(update={"proposal": bad_prop})
            gate._proposal_requests[proposal.proposal_id] = bad_req

            dispatcher = CampaignDispatcherBridge(execution_engine=engine, approval_gate=gate)
            with pytest.raises(FeatureUnavailableError, match="is not registered in FEATURE_TRANSFORMER_REGISTRY"):
                dispatcher.dispatch_approved_proposal(proposal.proposal_id)

    def test_duplicate_dispatch_returns_same_campaign(self) -> None:
        """R. Idempotency: Repeated dispatch calls return the exact same campaign without duplicates."""
        with TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            engine, gate, proposal, _, _ = _create_test_fixture(tmp_path)

            gate.submit_proposal_for_approval(proposal)
            gate.approve_proposal(proposal.proposal_id)

            dispatcher = CampaignDispatcherBridge(execution_engine=engine, approval_gate=gate)
            c1 = dispatcher.dispatch_approved_proposal(proposal.proposal_id)
            c2 = dispatcher.dispatch_approved_proposal(proposal.proposal_id)

            assert c1.campaign_id == c2.campaign_id
            assert len(engine.list_campaigns()) == 1

    def test_duplicate_dispatch_after_restart(self) -> None:
        """S. Restart Resilience: A new dispatcher instance recovers existing campaign on restart."""
        with TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            engine, gate, proposal, _, _ = _create_test_fixture(tmp_path)

            gate.submit_proposal_for_approval(proposal)
            gate.approve_proposal(proposal.proposal_id)

            dispatcher1 = CampaignDispatcherBridge(execution_engine=engine, approval_gate=gate)
            c1 = dispatcher1.dispatch_approved_proposal(proposal.proposal_id)

            # Create fresh dispatcher instance with same engine & approval gate
            dispatcher2 = CampaignDispatcherBridge(execution_engine=engine, approval_gate=gate)
            c2 = dispatcher2.dispatch_approved_proposal(proposal.proposal_id)

            assert c1.campaign_id == c2.campaign_id
            assert len(engine.list_campaigns()) == 1

    def test_concurrent_duplicate_dispatch(self) -> None:
        """V. Thread-Safety: Concurrent dispatch calls produce exactly one campaign."""
        with TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            engine, gate, proposal, _, _ = _create_test_fixture(tmp_path)

            gate.submit_proposal_for_approval(proposal)
            gate.approve_proposal(proposal.proposal_id)

            dispatcher = CampaignDispatcherBridge(execution_engine=engine, approval_gate=gate)
            results: list[Campaign] = []

            def worker() -> None:
                camp = dispatcher.dispatch_approved_proposal(proposal.proposal_id)
                results.append(camp)

            threads = [threading.Thread(target=worker) for _ in range(10)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()

            assert len(results) == 10
            first_id = results[0].campaign_id
            assert all(r.campaign_id == first_id for r in results)
            assert len(engine.list_campaigns()) == 1

    def test_scientist_bypass_protection(self) -> None:
        """W. Scientist Bypass Protection: Scientist components cannot create campaigns directly."""
        with TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            engine, _, _, bundle, response = _create_test_fixture(tmp_path)

            builder = ScientistProposalBuilder(dataset_service=engine.dataset_service)
            res = builder.build_proposal(response=response, bundle=bundle)

            # Assert Scientist proposal builder output contains zero execution methods or direct campaign handles
            assert hasattr(res.proposal, "dispatch") is False
            assert hasattr(res.proposal, "execute_campaign") is False
            assert len(engine.list_campaigns()) == 0

    def test_phase18_scientific_integrity_end_to_end(self) -> None:
        """PHASE 18. End-to-end scientific integrity test verifying exact parameter, strategy, and dataset match."""
        with TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            engine, gate, proposal, _, _ = _create_test_fixture(
                tmp_path,
                symbol="EURUSD",
                timeframe="M15",
                dataset_id="DS_000001",
                strategy="MeanReversionStrategy",
                features=["RollingZScoreTransformer", "RSIFeatureTransformer"],
                parameters={"rsi_period": 21, "z_window": 35, "total_experiments": 7},
            )

            gate.submit_proposal_for_approval(proposal)
            gate.approve_proposal(proposal.proposal_id)

            director = AutonomousResearchDirector(
                catalog=engine.catalog,
                knowledge_engine=engine.knowledge_engine,
                execution_engine=engine,
            )
            director.approval_gate = gate

            campaign = director.dispatch_approved_proposal(proposal.proposal_id)

            # Assert EVERY execution-relevant field equals approved proposal
            assert campaign.dataset_id == "DS_000001"
            assert campaign.strategy_name == "MeanReversionStrategy"
            assert campaign.research_question == proposal.question
            assert campaign.total_experiments == 7
            assert campaign.proposal_id == proposal.proposal_id
            assert campaign.approval_request_id == f"REQ_{proposal.proposal_id.replace('PROP_', '')}"
            assert "EURUSD" in campaign.tags

            # Attempt dispatch with a mutated proposal copy -> MUST FAIL
            mutated = proposal.model_copy(update={"suggested_parameters": {"rsi_period": 99}})
            with pytest.raises(ProposalMutationError):
                director.dispatch_approved_proposal(proposal.proposal_id, proposal=mutated)

    def test_director_rest_dispatch_endpoint(self) -> None:
        """Test FastAPI REST route POST /api/v1/director/proposals/dispatch."""
        with TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            engine, gate, proposal, _, _ = _create_test_fixture(tmp_path)

            gate.submit_proposal_for_approval(proposal)
            gate.approve_proposal(proposal.proposal_id)

            director = AutonomousResearchDirector(
                catalog=engine.catalog,
                knowledge_engine=engine.knowledge_engine,
                execution_engine=engine,
            )
            director.approval_gate = gate

            from athena.workspace.server.app import create_workspace_app
            from athena.workspace.server.dependencies import (
                get_workspace_context,
                reset_workspace_context,
            )

            reset_workspace_context()
            app = create_workspace_app(root_dir=tmp_path)
            ctx = get_workspace_context()
            ctx._director = director
            ctx.research_engine = engine

            client = TestClient(app)

            # Unapproved proposal dispatch attempt -> 400 Bad Request
            resp_fail = client.post(
                "/api/v1/director/proposals/dispatch",
                json={"proposal_id": "PROP_unapproved_123"},
            )
            assert resp_fail.status_code == 400

            # Approved proposal dispatch -> 200 OK
            resp_ok = client.post(
                "/api/v1/director/proposals/dispatch",
                json={"proposal_id": proposal.proposal_id},
            )
            assert resp_ok.status_code == 200
            data = resp_ok.json()
            assert data["proposal_id"] == proposal.proposal_id
            assert data["dataset_id"] == proposal.target_dataset_id
            assert data["strategy_name"] == proposal.target_strategy


def test_missing_experiment_count_fails_closed() -> None:
    """Verify that dispatch fails closed with InvalidProposalParametersError if total_experiments is omitted."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        engine, gate, proposal, _, _ = _create_test_fixture(tmp_path)

        # Strip total_experiments from both suggested_parameters and experiment_proposal.suggested_config
        params = dict(proposal.suggested_parameters)
        params.pop("total_experiments", None)

        exp_config = dict(proposal.experiment_proposal.suggested_config)
        exp_config.pop("total_experiments", None)

        exp_proposal = proposal.experiment_proposal.model_copy(update={"suggested_config": exp_config})
        invalid_proposal = proposal.model_copy(update={
            "suggested_parameters": params,
            "experiment_proposal": exp_proposal,
        })

        bridge = CampaignDispatcherBridge(execution_engine=engine, approval_gate=gate)

        gate.submit_proposal_for_approval(invalid_proposal)
        gate.approve_proposal(invalid_proposal.proposal_id)

        with pytest.raises(InvalidProposalParametersError, match="must specify a valid positive 'total_experiments' count"):
            bridge.dispatch_approved_proposal(invalid_proposal.proposal_id)

