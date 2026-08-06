"""Unit tests for Dashboard Home (Sprint 2 Part 0)."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from athena.workspace.server.app import create_workspace_app
from athena.workspace.server.routes.dashboard import get_dashboard_stats


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    """Create FastAPI TestClient fixture with isolated temporary root directory."""
    app = create_workspace_app(root_dir=tmp_path)
    return TestClient(app)


def test_get_dashboard_stats_endpoint_empty_catalog(client: TestClient) -> None:
    """Verify GET /api/v1/dashboard/stats returns clean metrics and empty state indicators."""
    response = client.get("/api/v1/dashboard/stats")
    assert response.status_code == 200
    data = response.json()

    assert "datasets_count" in data
    assert "experiments_count" in data
    assert "knowledge_findings_count" in data
    assert "running_jobs_count" in data
    assert "average_dsr" in data
    assert "average_sharpe" in data
    assert "director_status" in data
    assert "chart_metrics" in data

    assert data["datasets_count"] == 0
    assert data["experiments_count"] == 0
    assert data["recent_experiments"] == []
    assert data["latest_dataset"] is None


def test_dashboard_component_static_asset_served(client: TestClient) -> None:
    """Verify dashboard.js static component is served by FastAPI app."""
    response = client.get("/js/components/dashboard.js")
    assert response.status_code == 200
    content = response.text
    assert "renderDashboardView" in content
    assert "Research OS Home Dashboard" in content
    assert "dash-stat-cards" in content
    assert "dash-system-banner" in content


def test_index_html_contains_dashboard_sidebar_item(client: TestClient) -> None:
    """Verify index.html contains Dashboard Home navigation sidebar item."""
    response = client.get("/")
    assert response.status_code == 200
    html = response.text
    assert 'href="#/"' in html
    assert 'data-module="dashboard"' in html
    assert "Dashboard Home" in html
    assert "g h" in html


def test_direct_get_dashboard_stats() -> None:
    """Direct unit test for get_dashboard_stats helper function."""
    res = get_dashboard_stats()
    assert isinstance(res, dict)
    assert "datasets_count" in res
    assert "director_status" in res
    assert "chart_metrics" in res
