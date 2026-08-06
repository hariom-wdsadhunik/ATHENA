"""Unit tests for Research Workspace Foundation (Sprint 2 Part 1)."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from athena.workspace.server.app import create_workspace_app
from athena.workspace.server.routes.research import (
    ResearchParameterSpec,
    ResearchValidationRequest,
    list_available_strategies,
    validate_research_configuration,
)


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    """Create FastAPI TestClient fixture with isolated temporary root directory."""
    app = create_workspace_app(root_dir=tmp_path)
    return TestClient(app)


def test_list_strategies_endpoint(client: TestClient) -> None:
    """Verify GET /api/v1/research/strategies returns registered strategies."""
    response = client.get("/api/v1/research/strategies")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1

    strategy_names = [s["name"] for s in data]
    assert "MeanReversionStrategy" in strategy_names or "TrendFollowingStrategy" in strategy_names

    first_strat = data[0]
    assert "name" in first_strat
    assert "description" in first_strat
    assert "parameters" in first_strat


def test_validate_research_config_valid(client: TestClient) -> None:
    """Verify POST /api/v1/research/validate with a valid payload."""
    payload = {
        "question": "Can RSI oversold mean-reversion generate positive Sharpe on EURUSD M5?",
        "dataset_id": "DS_000001",
        "strategy_name": "MeanReversionStrategy",
        "validation_methods": ["Walk Forward", "CPCV", "Monte Carlo"],
        "max_experiments": 100,
        "max_runtime_seconds": 3600,
        "random_seed": 42,
        "priority": "NORMAL",
        "parameters": [
            {
                "name": "zscore_threshold",
                "type": "float",
                "min_val": 1.5,
                "max_val": 3.0,
                "step": 0.5,
                "default": 2.0,
            }
        ],
    }

    response = client.post("/api/v1/research/validate", json=payload)
    assert response.status_code == 200
    res = response.json()
    assert "valid" in res
    assert "summary" in res
    assert "estimated_combinations" in res
    assert "Walk Forward + CPCV + Monte Carlo" in res["summary"] or "None" in res["summary"]


def test_validate_research_config_short_question(client: TestClient) -> None:
    """Verify POST /api/v1/research/validate returns validation errors for short questions."""
    payload = {
        "question": "Hi",
        "dataset_id": "DS_000001",
        "strategy_name": "MeanReversionStrategy",
        "validation_methods": ["CPCV"],
        "max_experiments": 50,
        "max_runtime_seconds": 1800,
        "random_seed": 42,
        "priority": "NORMAL",
        "parameters": [],
    }

    response = client.post("/api/v1/research/validate", json=payload)
    assert response.status_code == 200
    res = response.json()
    assert res["valid"] is False
    assert any("Research question must be at least 5 characters long" in err for err in res["errors"])


def test_submit_research_job_endpoint(client: TestClient) -> None:
    """Verify POST /api/v1/research/submit queues job successfully for valid config."""
    payload = {
        "question": "Can ATR volatility breakout generate alpha on XAUUSD M5?",
        "dataset_id": "DS_000001",
        "strategy_name": "TrendFollowingStrategy",
        "validation_methods": ["CPCV"],
        "max_experiments": 50,
        "max_runtime_seconds": 1800,
        "random_seed": 1001,
        "priority": "HIGH",
        "parameters": [],
    }

    response = client.post("/api/v1/research/submit", json=payload)
    assert response.status_code == 200
    res = response.json()
    assert res["status"] in ("QUEUED", "VALIDATING", "GENERATING", "RUNNING", "COMPLETE", "submitted")
    assert "job_id" in res
    assert "JOB_" in res["job_id"]


def test_research_component_static_asset_served(client: TestClient) -> None:
    """Verify research.js static component is served by FastAPI app."""
    response = client.get("/js/components/research.js")
    assert response.status_code == 200
    content = response.text
    assert "renderResearchView" in content
    assert "Research Workspace" in content
    assert "res-question" in content
    assert "res-dataset-select" in content
    assert "res-strategy-select" in content
    assert "param-builder-list" in content


def test_index_html_contains_research_sidebar_item(client: TestClient) -> None:
    """Verify index.html contains Research Workspace navigation sidebar item."""
    response = client.get("/")
    assert response.status_code == 200
    html = response.text
    assert 'href="#/research"' in html
    assert 'data-module="research"' in html
    assert "Research Workspace" in html
    assert "g r" in html


def test_unit_list_available_strategies_direct() -> None:
    """Direct unit test for list_available_strategies helper function."""
    res = list_available_strategies()
    assert isinstance(res, list)
    assert len(res) >= 1
    for item in res:
        assert "name" in item
        assert "description" in item
        assert "parameters" in item


def test_unit_validate_research_config_direct() -> None:
    """Direct unit test for validate_research_configuration function."""
    req = ResearchValidationRequest(
        question="Testing London Breakout strategy hypothesis",
        dataset_id="DS_000001",
        strategy_name="MeanReversionStrategy",
        validation_methods=["Walk Forward", "CPCV"],
        max_experiments=200,
        max_runtime_seconds=3600,
        random_seed=777,
        priority="NORMAL",
        parameters=[
            ResearchParameterSpec(name="thresh", type="float", min_val=1.0, max_val=3.0, step=0.5)
        ],
    )
    val_res = validate_research_configuration(req)
    assert val_res.estimated_combinations == 5
    assert "MeanReversionStrategy" in val_res.summary
