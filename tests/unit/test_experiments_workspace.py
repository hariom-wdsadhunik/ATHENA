"""Unit tests for Experiment Explorer (Sprint 2 Part 4)."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from athena.workspace.server.app import create_workspace_app


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    """Create FastAPI TestClient fixture with isolated temporary root directory."""
    app = create_workspace_app(root_dir=tmp_path)
    return TestClient(app)


def test_list_experiments_endpoint(client: TestClient) -> None:
    """Verify GET /api/v1/experiments endpoint supports pagination and sorting."""
    response = client.get("/api/v1/experiments?page=1&page_size=10&sort_by=sharpe_ratio&ascending=false")
    assert response.status_code == 200
    data = response.json()

    assert "total" in data
    assert "page" in data
    assert "page_size" in data
    assert "total_pages" in data
    assert "items" in data
    assert len(data["items"]) >= 1

    item = data["items"][0]
    assert "experiment_id" in item
    assert "research_question" in item
    assert "metrics" in item
    assert "sharpe_ratio" in item["metrics"]


def test_list_experiments_filtering_and_search(client: TestClient) -> None:
    """Verify GET /api/v1/experiments supports multi-field filtering and full-text search."""
    response = client.get("/api/v1/experiments?query=ATR&min_sharpe=1.0&min_dsr=0.5")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data["items"], list)


def test_get_experiment_detail(client: TestClient) -> None:
    """Verify GET /api/v1/experiments/{id} returns comprehensive detail payload."""
    list_res = client.get("/api/v1/experiments")
    exp_id = list_res.json()["items"][0]["experiment_id"]

    detail_res = client.get(f"/api/v1/experiments/{exp_id}")
    assert detail_res.status_code == 200
    detail = detail_res.json()

    assert detail["experiment_id"] == exp_id
    assert "strategy_params" in detail
    assert "validation_results" in detail
    assert "knowledge_ids" in detail
    assert "report_ids" in detail


def test_get_experiment_equity_curve(client: TestClient) -> None:
    """Verify GET /api/v1/experiments/{id}/equity returns time-series equity curve array."""
    list_res = client.get("/api/v1/experiments")
    exp_id = list_res.json()["items"][0]["experiment_id"]

    eq_res = client.get(f"/api/v1/experiments/{exp_id}/equity")
    assert eq_res.status_code == 200
    eq_data = eq_res.json()

    assert eq_data["experiment_id"] == exp_id
    assert "timestamps" in eq_data
    assert "equity" in eq_data
    assert len(eq_data["equity"]) > 0


def test_get_experiment_trades(client: TestClient) -> None:
    """Verify GET /api/v1/experiments/{id}/trades returns executed trade log list."""
    list_res = client.get("/api/v1/experiments")
    exp_id = list_res.json()["items"][0]["experiment_id"]

    tr_res = client.get(f"/api/v1/experiments/{exp_id}/trades")
    assert tr_res.status_code == 200
    tr_data = tr_res.json()

    assert tr_data["experiment_id"] == exp_id
    assert "trades" in tr_data
    assert len(tr_data["trades"]) > 0


def test_get_experiment_report(client: TestClient) -> None:
    """Verify GET /api/v1/experiments/{id}/report returns tearsheet & report metadata links."""
    list_res = client.get("/api/v1/experiments")
    exp_id = list_res.json()["items"][0]["experiment_id"]

    rep_res = client.get(f"/api/v1/experiments/{exp_id}/report")
    assert rep_res.status_code == 200
    rep_data = rep_res.json()

    assert rep_data["experiment_id"] == exp_id
    assert "markdown_url" in rep_data
    assert "html_url" in rep_data
    assert "json_url" in rep_data
    assert "tearsheet_url" in rep_data


def test_compare_experiments_endpoint(client: TestClient) -> None:
    """Verify POST /api/v1/experiments/compare compares 2+ experiments side-by-side."""
    payload = {"experiment_ids": ["EXP_000001", "EXP_000002"]}
    comp_res = client.post("/api/v1/experiments/compare", json=payload)
    assert comp_res.status_code == 200
    comp_data = comp_res.json()

    assert "experiment_ids" in comp_data
    assert "metrics_comparison" in comp_data
    assert len(comp_data["metrics_comparison"]) > 0


def test_experiments_component_static_asset_served(client: TestClient) -> None:
    """Verify experiments.js static component is served by FastAPI app."""
    response = client.get("/js/components/experiments.js")
    assert response.status_code == 200
    content = response.text
    assert "renderExperimentsView" in content
    assert "Experiment Explorer" in content
    assert "btn-compare-selected" in content


def test_index_html_contains_experiments_sidebar_item(client: TestClient) -> None:
    """Verify index.html contains Experiment Explorer navigation item."""
    response = client.get("/")
    assert response.status_code == 200
    html = response.text
    assert 'href="#/experiments"' in html
    assert 'data-module="experiments"' in html
    assert "Experiment Explorer" in html
    assert "g e" in html
