"""Unit tests for Campaign Manager (Sprint 2 Part 5)."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from athena.models.campaign import Campaign, CampaignStatus
from athena.research.execution import ResearchExecutionEngine
from athena.workspace.server.app import create_workspace_app


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    """Create FastAPI TestClient fixture with isolated temporary root directory."""
    app = create_workspace_app(root_dir=tmp_path)
    return TestClient(app)


def test_campaign_domain_model() -> None:
    """Verify Campaign domain model serialization and defaults."""
    camp = Campaign(
        campaign_id="CMP_0001",
        name="Test Campaign Mission",
        description="Testing quantitative hypothesis",
        research_question="Does mean reversion hold?",
        strategy_name="MeanReversionStrategy",
        created_at="2026-08-01T10:00:00Z",
    )
    assert camp.campaign_id == "CMP_0001"
    assert camp.status == CampaignStatus.QUEUED
    data = camp.to_dict()
    assert data["campaign_id"] == "CMP_0001"
    assert data["status"] == "QUEUED"


def test_execution_engine_campaign_lifecycle(tmp_path: Path) -> None:
    """Verify ResearchExecutionEngine campaign lifecycle transitions."""
    engine = ResearchExecutionEngine(root_dir=tmp_path)

    # 1. Create campaign
    camp = engine.create_campaign({
        "name": "Gold Alpha Campaign",
        "description": "Gold mean reversion parameter sweep",
        "research_question": "Does z-score generate alpha on XAUUSD?",
        "strategy_name": "MeanReversionStrategy",
        "total_experiments": 10,
    })
    assert camp.campaign_id == "CMP_0001"
    assert camp.status == CampaignStatus.QUEUED

    # 2. List & Get
    camps = engine.list_campaigns()
    assert len(camps) == 1
    assert engine.get_campaign("CMP_0001") is not None

    # 3. Start campaign
    assert engine.start_campaign("CMP_0001", submit_jobs=False) is True
    updated = engine.get_campaign("CMP_0001")
    assert updated is not None
    assert updated.status == CampaignStatus.RUNNING

    # 4. Pause campaign
    assert engine.pause_campaign("CMP_0001") is True
    assert engine.get_campaign("CMP_0001").status == CampaignStatus.PAUSED

    # 5. Resume campaign
    assert engine.resume_campaign("CMP_0001", submit_jobs=False) is True
    assert engine.get_campaign("CMP_0001").status == CampaignStatus.RUNNING

    # 6. Cancel campaign
    assert engine.cancel_campaign("CMP_0001") is True
    assert engine.get_campaign("CMP_0001").status == CampaignStatus.CANCELLED

    # 7. Summary
    summary = engine.get_campaign_summary("CMP_0001")
    assert summary is not None
    assert summary.campaign_id == "CMP_0001"


def test_campaign_rest_endpoints(client: TestClient) -> None:
    """Verify REST API routes under /api/v1/campaigns."""
    # 1. List campaigns
    res = client.get("/api/v1/campaigns")
    assert res.status_code == 200
    data = res.json()
    assert "items" in data
    assert len(data["items"]) >= 1

    # 2. Create campaign via POST
    payload = {
        "name": "Crypto Momentum Campaign",
        "description": "BTC volatility breakout strategy",
        "dataset_id": "DS_BTCUSD",
        "research_question": "Can momentum capture trend shifts?",
        "strategy_name": "TrendFollowingStrategy",
        "total_experiments": 12,
    }
    create_res = client.post("/api/v1/campaigns", json=payload)
    assert create_res.status_code == 200
    created = create_res.json()
    cid = created["campaign_id"]

    # 3. Detail
    detail_res = client.get(f"/api/v1/campaigns/{cid}")
    assert detail_res.status_code == 200
    assert detail_res.json()["name"] == "Crypto Momentum Campaign"

    # 4. Start, Pause, Resume, Cancel
    assert client.post(f"/api/v1/campaigns/{cid}/start?submit_jobs=false").status_code == 200
    assert client.post(f"/api/v1/campaigns/{cid}/pause").status_code == 200
    assert client.post(f"/api/v1/campaigns/{cid}/resume?submit_jobs=false").status_code == 200
    assert client.post(f"/api/v1/campaigns/{cid}/cancel").status_code == 200

    # 5. Experiments owned
    exp_res = client.get(f"/api/v1/campaigns/{cid}/experiments")
    assert exp_res.status_code == 200
    assert exp_res.json()["total"] == 12

    # 6. Summary
    sum_res = client.get(f"/api/v1/campaigns/{cid}/summary")
    assert sum_res.status_code == 200
    assert "throughput_per_minute" in sum_res.json()

    # 7. Delete / Archive
    del_res = client.delete(f"/api/v1/campaigns/{cid}")
    assert del_res.status_code == 200


def test_dashboard_campaign_metrics_integration(client: TestClient) -> None:
    """Verify Dashboard /stats includes Campaign metrics."""
    res = client.get("/api/v1/dashboard/stats")
    assert res.status_code == 200
    stats = res.json()

    assert "active_campaigns" in stats
    assert "campaign_progress" in stats
    assert "campaign_success_rate" in stats
    assert "latest_campaign" in stats


def test_experiment_explorer_campaign_tag_integration(client: TestClient) -> None:
    """Verify Experiment Explorer items include campaign_id & campaign_name."""
    res = client.get("/api/v1/experiments")
    assert res.status_code == 200
    items = res.json()["items"]
    assert len(items) >= 1
    assert "campaign_id" in items[0]
    assert "campaign_name" in items[0]
