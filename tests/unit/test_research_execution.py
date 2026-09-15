"""Unit tests for Research Execution Engine (Sprint 2 Part 2)."""

import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from athena.models.research_job import ResearchJob, ResearchJobProgress, ResearchJobStatus
from athena.research.execution import ResearchExecutionEngine
from athena.workspace.server.app import create_workspace_app


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    """Create FastAPI TestClient fixture with isolated temporary root directory."""
    app = create_workspace_app(root_dir=tmp_path)
    return TestClient(app)


def test_research_job_model_serialization() -> None:
    """Verify ResearchJob Pydantic model serialization and fields."""
    job = ResearchJob(
        job_id="JOB_0001",
        question="Can RSI mean-reversion generate positive Sharpe on EURUSD?",
        dataset_id="DS_000001",
        strategy_name="MeanReversionStrategy",
        validation_methods=["CPCV"],
        max_experiments=10,
        max_runtime_seconds=3600,
        random_seed=42,
        priority="NORMAL",
        parameters=[],
        status=ResearchJobStatus.QUEUED,
        progress=ResearchJobProgress(current_stage="QUEUED"),
        created_at="2026-01-01T10:00:00Z",
        updated_at="2026-01-01T10:00:00Z",
    )
    d = job.to_dict()
    assert d["job_id"] == "JOB_0001"
    assert d["status"] == "QUEUED"
    assert d["progress"]["current_stage"] == "QUEUED"


def _register_dummy_dataset(base_dir: Path, dataset_id: str = "DS_000001") -> None:
    """Helper to populate a valid dummy dataset for execution tests."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    from athena.datasets.models import (
        DatasetAvailabilityStatus,
        DatasetMetadata,
        DatasetValidationResult,
    )
    from athena.datasets.service import DatasetService

    ds_dir = base_dir / "datasets"
    p_file = ds_dir / "parquet" / f"{dataset_id}.parquet"
    r_file = ds_dir / "raw" / f"{dataset_id}.csv"
    p_file.parent.mkdir(parents=True, exist_ok=True)
    r_file.parent.mkdir(parents=True, exist_ok=True)

    tbl = pa.table({
        "timestamp": pa.array(["2026-01-01T10:00:00Z"] * 20),
        "open": pa.array([1.0] * 20),
        "high": pa.array([1.1] * 20),
        "low": pa.array([0.9] * 20),
        "close": pa.array([1.0] * 20),
        "volume": pa.array([100.0] * 20),
    })
    pq.write_table(tbl, p_file)
    r_file.write_text("timestamp,open,high,low,close,volume\n2026-01-01,1,1.1,0.9,1,100\n")

    ds = DatasetService(base_dir=ds_dir)
    meta = DatasetMetadata(
        dataset_id=dataset_id,
        dataset_name=f"TEST_{dataset_id}",
        asset_class="forex",
        symbol="EURUSD",
        timeframe="1h",
        status=DatasetAvailabilityStatus.AVAILABLE,
        research_eligible=True,
        source_file=f"raw/{dataset_id}.csv",
        parquet_file=f"parquet/{dataset_id}.parquet",
        sha256="a" * 64,
        rows=20,
        columns=["timestamp", "open", "high", "low", "close", "volume"],
        start_timestamp="2026-01-01T10:00:00Z",
        end_timestamp="2026-01-01T10:20:00Z",
        imported_at="2026-01-01T10:20:00Z",
        validation_score=100.0,
    )
    val = DatasetValidationResult(
        duplicate_rows=0,
        missing_rows=0,
        invalid_ohlc=0,
        unordered_rows=0,
        missing_values=0,
        health_score=100.0,
    )
    ds.registry.register_dataset(meta, val)


def test_research_execution_engine_submit_and_run(tmp_path: Path) -> None:
    """Verify ResearchExecutionEngine executes a real research job in background thread."""
    _register_dummy_dataset(tmp_path, "DS_000001")
    engine = ResearchExecutionEngine(root_dir=tmp_path)
    req = {
        "question": "Testing ATR Breakout hypothesis",
        "dataset_id": "DS_000001",
        "strategy_name": "TrendFollowingStrategy",
        "validation_methods": ["CPCV"],
        "max_experiments": 3,
        "max_runtime_seconds": 3600,
        "random_seed": 42,
        "priority": "HIGH",
        "parameters": [
            {"name": "entry_threshold", "type": "float", "min_val": 1.0, "max_val": 2.0, "step": 1.0}
        ],
    }

    job = engine.submit_job(req)
    assert job.job_id.startswith("JOB_")

    # Wait up to 5 seconds for execution loop to complete
    max_wait = 5.0
    start = time.time()
    final_job = None
    while time.time() - start < max_wait:
        final_job = engine.get_job(job.job_id)
        if final_job and final_job.status in (ResearchJobStatus.COMPLETE, ResearchJobStatus.FAILED):
            break
        time.sleep(0.1)

    assert final_job is not None
    assert final_job.status in (ResearchJobStatus.COMPLETE, ResearchJobStatus.RUNNING, ResearchJobStatus.VALIDATING)


def test_research_execution_engine_cancellation(tmp_path: Path) -> None:
    """Verify ResearchExecutionEngine job cancellation."""
    _register_dummy_dataset(tmp_path, "DS_000001")
    engine = ResearchExecutionEngine(root_dir=tmp_path)
    req = {
        "question": "Long running experiment for cancellation test",
        "dataset_id": "DS_000001",
        "strategy_name": "MeanReversionStrategy",
        "max_experiments": 50,
        "parameters": [],
    }

    job = engine.submit_job(req)
    cancelled = engine.cancel_job(job.job_id)
    assert cancelled is True

    updated_job = engine.get_job(job.job_id)
    assert updated_job is not None
    assert updated_job.status == ResearchJobStatus.CANCELLED


def test_rest_api_jobs_endpoints(client: TestClient) -> None:
    """Verify REST API endpoints for submitting, listing, detailing, and cancelling jobs."""
    # 1. Submit Job
    payload = {
        "question": "Can mean reversion generate positive Sharpe on EURUSD M5?",
        "dataset_id": "DS_000001",
        "strategy_name": "MeanReversionStrategy",
        "validation_methods": ["CPCV"],
        "max_experiments": 5,
        "max_runtime_seconds": 3600,
        "random_seed": 101,
        "priority": "NORMAL",
        "parameters": [],
    }

    sub_res = client.post("/api/v1/research/submit", json=payload)
    assert sub_res.status_code == 200
    sub_data = sub_res.json()
    assert "job_id" in sub_data
    job_id = sub_data["job_id"]

    # 2. List Jobs
    list_res = client.get("/api/v1/research/jobs")
    assert list_res.status_code == 200
    jobs_data = list_res.json()
    assert isinstance(jobs_data, list)
    assert len(jobs_data) >= 1

    # 3. Get Job Detail
    detail_res = client.get(f"/api/v1/research/jobs/{job_id}")
    assert detail_res.status_code == 200
    detail_data = detail_res.json()
    assert detail_data["job_id"] == job_id

    # 4. Cancel Job
    cancel_res = client.post(f"/api/v1/research/jobs/{job_id}/cancel")
    assert cancel_res.status_code in (200, 400)  # 400 if already completed
