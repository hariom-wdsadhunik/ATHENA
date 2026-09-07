"""Comprehensive Mock Provider Suite & Pipeline Unit Tests (ENG-30 / Task 21.9).

Validates:
1. Reusable, deterministic MockLLMProvider contract implementation.
2. Complete coverage of all 9 LLMErrorCategory states.
3. Fallback to DeterministicScientist across all provider failure modes.
4. Grounded CitationValidator integration with MockLLMProvider responses.
5. ScientistProposalBuilder and HumanApprovalGate isolation from mock reasoning.
6. Secret safety and operational telemetry isolation invariants.
7. REST API endpoint execution with MockLLMProvider injection.
"""

from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import pytest
from fastapi.testclient import TestClient

from athena.catalog.models import ExperimentRecord
from athena.datasets.models import DatasetMetadata, DatasetValidationResult
from athena.director.approval.models import ApprovalStatus
from athena.director.engine import AutonomousResearchDirector
from athena.research.execution import ResearchExecutionEngine
from athena.scientist.llm import (
    AbstractLLMProvider,
    LLMErrorCategory,
    LLMOperationalMetadata,
    LLMProviderRequest,
    LLMProviderResponse,
)
from athena.scientist.llm.response import (
    ClaimType,
    MetricClaim,
    ScientistClaim,
    ScientistLLMResponse,
    ScientistResponseStatus,
)
from athena.scientist.service import ScientistWorkspaceService
from athena.workspace.server.app import create_workspace_app
from athena.workspace.server.dependencies import get_workspace_context, reset_workspace_context


class MockLLMProvider(AbstractLLMProvider):
    """Deterministic, configurable mock implementation of AbstractLLMProvider for offline testing."""

    def __init__(
        self,
        mode: LLMErrorCategory = LLMErrorCategory.SUCCESS,
        provider_name: str = "mock_provider",
        default_model: str = "mock-nemotron-v1",
        api_key: str | None = "mock-api-key-secret-12345",
        timeout_seconds: float = 30.0,
        canned_response: ScientistLLMResponse | None = None,
        canned_raw_content: str | None = None,
        canned_structured: dict[str, Any] | None = None,
        error_message: str | None = None,
    ) -> None:
        self._provider_name = provider_name
        self._default_model = default_model
        self._api_key = api_key
        self.timeout_seconds = timeout_seconds
        self.mode = mode
        self.canned_response = canned_response
        self.canned_raw_content = canned_raw_content
        self.canned_structured = canned_structured
        self.error_message = error_message
        self.recorded_requests: list[LLMProviderRequest] = []
        self.response_queue: list[LLMProviderResponse] = []

    @property
    def provider_name(self) -> str:
        return self._provider_name

    @property
    def default_model_name(self) -> str:
        return self._default_model

    def queue_response(self, response: LLMProviderResponse) -> None:
        """Queue a specific response to be returned on subsequent generate call."""
        self.response_queue.append(response)

    def generate(self, request: LLMProviderRequest) -> LLMProviderResponse:
        self.recorded_requests.append(request)

        if self.response_queue:
            return self.response_queue.pop(0)

        target_model = request.model_name or self._default_model
        metadata = LLMOperationalMetadata(
            provider_name=self.provider_name,
            model_name=target_model,
            latency_seconds=0.01,
            input_tokens=120,
            output_tokens=80,
            total_tokens=200,
            request_id=request.request_id,
            cost_estimate_usd=None,
        )

        if self.mode == LLMErrorCategory.SUCCESS:
            if self.canned_response:
                structured_dump = self.canned_response.model_dump(mode="json")
                raw_json = self.canned_response.to_json()
                return LLMProviderResponse(
                    status=LLMErrorCategory.SUCCESS,
                    content=raw_json,
                    structured_payload=structured_dump,
                    operational_metadata=metadata,
                )
            elif self.canned_structured:
                return LLMProviderResponse(
                    status=LLMErrorCategory.SUCCESS,
                    content=self.canned_raw_content or str(self.canned_structured),
                    structured_payload=self.canned_structured,
                    operational_metadata=metadata,
                )
            elif self.canned_raw_content:
                return LLMProviderResponse(
                    status=LLMErrorCategory.SUCCESS,
                    content=self.canned_raw_content,
                    structured_payload=None,
                    operational_metadata=metadata,
                )
            else:
                default_struct = {
                    "schema_version": "1.0.0",
                    "response_id": "RESP_MOCK_001",
                    "bundle_id": request.context_data.get("bundle_id", "BND_MOCK"),
                    "question": request.prompt,
                    "response_status": "VALID",
                    "summary_conclusion": "Mock reasoning conclusion derived cleanly.",
                    "claims": [],
                    "metric_claims": [],
                    "supporting_citation_ids": [],
                    "contradicting_citation_ids": [],
                    "referenced_strategies": ["MeanReversionStrategy"],
                    "referenced_features": ["RollingZScoreTransformer"],
                    "proposed_experiment": None,
                    "overall_uncertainty": {"uncertainty_level": "LOW", "qualitative_rationale": "Mock reasoning"},
                }
                return LLMProviderResponse(
                    status=LLMErrorCategory.SUCCESS,
                    content=str(default_struct),
                    structured_payload=default_struct,
                    operational_metadata=metadata,
                )
        else:
            return LLMProviderResponse(
                status=self.mode,
                error_message=self.error_message or f"Simulated mock provider failure: {self.mode.value}",
                operational_metadata=metadata,
            )


def _setup_mock_test_workspace(
    tmp_path: Path, mock_provider: MockLLMProvider | None = None
) -> tuple[TestClient, ResearchExecutionEngine, AutonomousResearchDirector, ScientistWorkspaceService]:
    reset_workspace_context()
    app = create_workspace_app(root_dir=tmp_path)
    ctx = get_workspace_context(root_dir=tmp_path)
    engine = ctx.research_engine
    director = ctx.get_director()

    ds_meta = DatasetMetadata(
        dataset_id="DS_000001",
        dataset_name="EURUSD_M15_DS_000001",
        asset_class="forex",
        symbol="EURUSD",
        timeframe="m15",
        source_file="raw/EURUSD.csv",
        parquet_file="parquet/DS_000001.parquet",
        sha256="b" * 64,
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

    exp_rec = ExperimentRecord(
        experiment_id="EXP_000001",
        strategy_name="MeanReversionStrategy",
        symbol="EURUSD",
        timeframe="M15",
        dataset_id="DS_000001",
        parameters={"rsi_period": 14},
        metrics={"sharpe_ratio": 1.8, "max_drawdown": 0.12},
        validation_method="CPCV",
        status="COMPLETED",
        timestamp_utc="2026-01-01T00:00:00Z",
        execution_time_seconds=1.5,
        git_commit_hash="c3ca8a9",
        dataset_sha256="b" * 64,
        config_sha256="a" * 64,
        created_at_utc="2026-01-01T00:00:00Z",
    )
    ctx.catalog.registry.register(exp_rec)

    provider = mock_provider or MockLLMProvider()
    service = ScientistWorkspaceService(
        catalog=ctx.catalog,
        dataset_service=engine.dataset_service,
        approval_gate=director.approval_gate,
        provider=provider,
    )
    ctx._scientist_service = service

    client = TestClient(app)
    return client, engine, director, service


def test_mock_provider_successful_reasoning_flow() -> None:
    """1. Verify successful reasoning flow via MockLLMProvider."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        mock = MockLLMProvider(mode=LLMErrorCategory.SUCCESS)
        client, engine, director, service = _setup_mock_test_workspace(tmp_path, mock_provider=mock)

        bundle = service.build_evidence(question="Evaluate MeanReversionStrategy on EURUSD M15")
        response, source = service.execute_reasoning(bundle)

        assert source == "mock_provider"
        assert response.response_status == ScientistResponseStatus.VALID
        assert len(mock.recorded_requests) == 1
        assert mock.recorded_requests[0].model_name == "mock-nemotron-v1"


@pytest.mark.parametrize(
    "error_category",
    [
        LLMErrorCategory.UNAVAILABLE,
        LLMErrorCategory.TIMEOUT,
        LLMErrorCategory.RATE_LIMITED,
        LLMErrorCategory.AUTHENTICATION_ERROR,
        LLMErrorCategory.NETWORK_ERROR,
        LLMErrorCategory.INVALID_RESPONSE,
        LLMErrorCategory.PROVIDER_ERROR,
        LLMErrorCategory.UNKNOWN_ERROR,
    ],
)
def test_mock_provider_all_error_categories_trigger_fallback(error_category: LLMErrorCategory) -> None:
    """2. Verify all 8 error categories safely fall back to DeterministicScientist."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        mock = MockLLMProvider(mode=error_category, error_message=f"Simulated error: {error_category.value}")
        client, engine, director, service = _setup_mock_test_workspace(tmp_path, mock_provider=mock)

        bundle = service.build_evidence(question="Evaluate MeanReversionStrategy Sharpe ratio")
        response, source = service.execute_reasoning(bundle)

        assert source == "deterministic_fallback"
        assert response.response_status == ScientistResponseStatus.VALID


def test_mock_provider_malformed_json_fallback() -> None:
    """3. Verify malformed raw JSON response triggers fallback cleanly without crashing."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        mock = MockLLMProvider(mode=LLMErrorCategory.SUCCESS, canned_raw_content="INVALID_NOT_JSON {{{")
        client, engine, director, service = _setup_mock_test_workspace(tmp_path, mock_provider=mock)

        bundle = service.build_evidence(question="Evaluate MeanReversionStrategy Sharpe ratio")
        response, source = service.execute_reasoning(bundle)

        assert source == "deterministic_fallback"
        assert response.response_status == ScientistResponseStatus.VALID


def test_mock_provider_citation_validation_integration() -> None:
    """4. Verify CitationValidator validates claims from MockLLMProvider response."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        client, engine, director, service = _setup_mock_test_workspace(tmp_path)

        bundle = service.build_evidence(question="Evaluate MeanReversionStrategy")

        # Grounded response referencing real citation from evidence bundle
        cit_id = bundle.experiments[0].citation_id if bundle.experiments else "CIT-EXP-EXP_000001"
        valid_llm_resp = ScientistLLMResponse(
            response_id="RESP_MOCK_002",
            bundle_id=bundle.bundle_id,
            question=bundle.question,
            response_status=ScientistResponseStatus.VALID,
            summary_conclusion="MeanReversionStrategy achieved Sharpe 1.8.",
            claims=[
                ScientistClaim(
                    claim_id="CLM-001",
                    statement="Sharpe ratio was 1.8 on EURUSD.",
                    claim_type=ClaimType.OBSERVATION,
                    citation_ids=[cit_id],
                )
            ],
            metric_claims=[
                MetricClaim(metric_name="sharpe_ratio", claimed_value=1.8, citation_ids=[cit_id])
            ],
            supporting_citation_ids=[cit_id],
        )

        val_result = service.validate_citations(valid_llm_resp, bundle)
        assert val_result.is_valid is True
        assert len(val_result.claim_details) >= 1


def test_mock_provider_proposal_build_and_human_approval_isolation() -> None:
    """5. Verify mock reasoning flow creates PENDING approval request and NO campaign."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        client, engine, director, service = _setup_mock_test_workspace(tmp_path)

        res = service.execute_full_pipeline(
            question="Which strategy performed best for Sharpe ratio on EURUSD?",
            submit_for_approval=True,
        )

        assert res["reasoning_source"] in ("mock_provider", "deterministic_fallback")
        assert res["proposal_build"]["is_success"] is True
        req = res["approval_request"]
        assert req is not None
        assert req["status"] == ApprovalStatus.PENDING.value

        # Mandatory Governance Invariant: Zero campaigns created at proposal stage
        campaigns = engine.list_campaigns()
        assert len(campaigns) == 0


def test_mock_provider_secret_and_operational_isolation() -> None:
    """6. Verify operational telemetry and secret safety invariants."""
    mock = MockLLMProvider(api_key="nvapi-SECRET-TEST-KEY-999")
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        client, engine, director, service = _setup_mock_test_workspace(tmp_path, mock_provider=mock)

        settings = service.get_settings()
        assert settings["api_key_configured"] is True
        assert "nvapi-SECRET-TEST-KEY-999" not in str(settings)

        # Operational metadata check
        req = LLMProviderRequest(prompt="Test prompt")
        resp = mock.generate(req)
        meta = resp.operational_metadata.model_dump()
        assert meta["provider_name"] == "mock_provider"
        assert meta["total_tokens"] == 200
        assert "sharpe_ratio" not in meta
        assert "deflated_sharpe_ratio" not in meta


def test_mock_provider_fastapi_endpoint_integration() -> None:
    """7. Verify REST API /api/v1/scientist/reason executes using MockLLMProvider."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        mock = MockLLMProvider(mode=LLMErrorCategory.SUCCESS)
        client, engine, director, service = _setup_mock_test_workspace(tmp_path, mock_provider=mock)

        resp = client.post(
            "/api/v1/scientist/reason",
            json={
                "question": "Which strategy has highest Sharpe ratio on EURUSD M15?",
                "strategy_names": ["MeanReversionStrategy"],
                "symbol": "EURUSD",
                "timeframe": "M15",
                "submit_for_approval": True,
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["reasoning_source"] == "mock_provider"
        assert data["proposal_build"]["is_success"] is True
        assert data["approval_request"]["status"] == "PENDING"
