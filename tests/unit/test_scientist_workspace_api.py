"""Unit and REST API Test Suite for Scientist Workspace & Settings UI (ENG-29 / Task 21.8).

Validates:
1. Safe settings API endpoint GET /api/v1/scientist/settings (zero secret leakage).
2. Evidence bundle generation API endpoint POST /api/v1/scientist/evidence.
3. Grounded reasoning & proposal construction API endpoint POST /api/v1/scientist/reason.
4. Complete end-to-end scientific research pipeline (Question -> Reasoning -> Approval -> Campaign Dispatch).
5. Secret isolation invariant: NVIDIA_API_KEY is NEVER exposed in API payloads, logs, or settings.
"""

import os
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from athena.datasets.models import DatasetMetadata, DatasetValidationResult
from athena.director.engine import AutonomousResearchDirector
from athena.research.execution import ResearchExecutionEngine
from athena.workspace.server.app import create_workspace_app
from athena.workspace.server.dependencies import get_workspace_context, reset_workspace_context


def _setup_test_workspace(tmp_path: Path) -> tuple[TestClient, ResearchExecutionEngine, AutonomousResearchDirector]:
    """Helper to initialize a clean workspace test environment with registered dataset."""
    reset_workspace_context()
    app = create_workspace_app(root_dir=tmp_path)
    ctx = get_workspace_context(root_dir=tmp_path)
    engine = ctx.research_engine
    director = ctx.get_director()

    # Register dataset in WorkspaceContext's DatasetService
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

    from athena.catalog.models import ExperimentRecord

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

    client = TestClient(app)
    return client, engine, director


def test_scientist_settings_endpoint_secret_safety() -> None:
    """A. GET /api/v1/scientist/settings returns safe metadata without exposing secrets."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        fake_key = "nvapi-SECRET-TEST-KEY-123456789"
        os.environ["NVIDIA_API_KEY"] = fake_key
        try:
            client, _, _ = _setup_test_workspace(tmp_path)

            resp = client.get("/api/v1/scientist/settings")
            assert resp.status_code == 200
            data = resp.json()

            assert "provider_name" in data
            assert "default_model" in data
            assert "timeout_seconds" in data
            assert data["api_key_configured"] is True
            assert data["fallback_enabled"] is True

            # SECURITY GUARANTEE: Secret key MUST NOT be present in keys or values
            raw_json = resp.text
            assert fake_key not in raw_json
            assert "NVIDIA_API_KEY" not in data
            assert "api_key" not in data
        finally:
            os.environ.pop("NVIDIA_API_KEY", None)


def test_build_evidence_endpoint() -> None:
    """B. POST /api/v1/scientist/evidence builds bounded EvidenceBundle."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        client, _, _ = _setup_test_workspace(tmp_path)

        resp = client.post(
            "/api/v1/scientist/evidence",
            json={
                "question": "Evaluate MeanReversionStrategy on EURUSD",
                "strategy_names": ["MeanReversionStrategy"],
                "symbol": "EURUSD",
                "timeframe": "M15",
            },
        )
        assert resp.status_code == 200
        data = resp.json()

        assert "bundle_id" in data
        assert data["question"] == "Evaluate MeanReversionStrategy on EURUSD"
        assert "experiments" in data
        assert "datasets" in data


def test_execute_grounded_reasoning_endpoint() -> None:
    """C. POST /api/v1/scientist/reason executes full grounded pipeline."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        client, _, _ = _setup_test_workspace(tmp_path)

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

        assert "evidence_bundle" in data
        assert "scientist_response" in data
        assert "reasoning_source" in data
        assert "citation_validation" in data
        assert "proposal_build" in data
        assert "approval_request" in data

        assert data["proposal_build"]["is_success"] is True, f"Proposal build failed: {data['proposal_build']}"
        req = data["approval_request"]
        assert req is not None
        assert req["status"] == "PENDING"
        assert "proposal" in req


def test_full_workspace_scientist_end_to_end_lifecycle() -> None:
    """D. End-to-end lifecycle: Scientist Reason -> Approval -> Campaign Dispatch."""
    with TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        client, engine, director = _setup_test_workspace(tmp_path)

        # 1. Execute Scientist Reasoning & Proposal Generation
        reason_resp = client.post(
            "/api/v1/scientist/reason",
            json={
                "question": "Which strategy performed best for Sharpe ratio on EURUSD?",
                "strategy_names": ["MeanReversionStrategy"],
                "symbol": "EURUSD",
                "timeframe": "M15",
                "submit_for_approval": True,
            },
        )
        assert reason_resp.status_code == 200
        reason_data = reason_resp.json()
        assert reason_data["proposal_build"]["is_success"] is True
        proposal_id = reason_data["proposal_build"]["proposal"]["proposal_id"]

        # 2. Inspect Pending Proposals via Director REST route
        pending_resp = client.get("/api/v1/director/proposals/pending")
        assert pending_resp.status_code == 200
        pending_list = pending_resp.json()
        assert len(pending_list) >= 1
        assert any(p["proposal_id"] == proposal_id for p in pending_list)

        # 3. Approve Proposal via Director REST route
        approve_resp = client.post(
            "/api/v1/director/proposals/approve",
            json={"proposal_id": proposal_id, "approver_id": "HUMAN_QUANT_001"},
        )
        assert approve_resp.status_code == 200
        assert approve_resp.json()["status"] == "APPROVED"

        # 4. Dispatch Approved Proposal to Campaign Execution Engine via REST route
        dispatch_resp = client.post(
            "/api/v1/director/proposals/dispatch",
            json={"proposal_id": proposal_id},
        )
        assert dispatch_resp.status_code == 200
        campaign_data = dispatch_resp.json()
        assert campaign_data["dataset_id"] == "DS_000001"
        assert campaign_data["strategy_name"] == "MeanReversionStrategy"

        # 5. Verify Campaign in ResearchExecutionEngine
        campaigns = engine.list_campaigns()
        assert len(campaigns) >= 1
        assert any(c.campaign_id == campaign_data["campaign_id"] for c in campaigns)
