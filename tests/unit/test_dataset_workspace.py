"""Unit Tests for Interactive Dataset Management Workspace (tests/unit/test_dataset_workspace.py)."""

from collections.abc import Generator
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from athena.workspace.server.app import create_workspace_app
from athena.workspace.server.routes import datasets as datasets_route_module


@pytest.fixture
def api_client(tmp_path: Path) -> Generator[TestClient, None, None]:
    """Fixture providing TestClient isolated in a temporary directory."""
    temp_datasets_dir = tmp_path / "workspace_test_datasets"
    temp_datasets_dir.mkdir(parents=True, exist_ok=True)

    orig_service = datasets_route_module.service
    datasets_route_module.service = datasets_route_module.DatasetService(base_dir=temp_datasets_dir)

    app = create_workspace_app(root_dir=tmp_path)
    try:
        yield TestClient(app)
    finally:
        datasets_route_module.service = orig_service


@pytest.fixture
def sample_csv_bytes() -> bytes:
    """Fixture returning valid MT5 CSV byte stream."""
    lines = [
        "<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\t<TICKVOL>\t<VOL>\t<SPREAD>\n",
        "2026.01.01\t10:00:00\t1.0850\t1.0860\t1.0845\t1.0855\t150\t150000\t10\n",
        "2026.01.01\t10:05:00\t1.0855\t1.0870\t1.0850\t1.0865\t200\t200000\t10\n",
        "2026.01.01\t10:10:00\t1.0865\t1.0880\t1.0860\t1.0875\t180\t180000\t10\n",
    ]
    return "".join(lines).encode("utf-8")


class TestDatasetWorkspaceUIAndEndpoints:
    """Comprehensive test suite for Dataset Workspace static UI assets and endpoints."""

    def test_static_datasets_js_component_serving(self, api_client: TestClient) -> None:
        resp = api_client.get("/js/components/datasets.js")
        assert resp.status_code == 200
        assert "renderDatasetsView" in resp.text
        assert "Interactive Dataset Management Workspace" in resp.text

    def test_static_index_html_contains_datasets_nav_item(self, api_client: TestClient) -> None:
        resp = api_client.get("/")
        assert resp.status_code == 200
        assert 'href="#/datasets"' in resp.text
        assert 'data-module="datasets"' in resp.text
        assert "header-active-dataset" in resp.text

    def test_get_dataset_preview_success_and_404(
        self, api_client: TestClient, sample_csv_bytes: bytes
    ) -> None:
        # 404 test
        r_404 = api_client.get("/api/v1/datasets/DS_999999/preview")
        assert r_404.status_code == 404

        # Import
        files = {"file": ("XAUUSD_M5.csv", BytesIO(sample_csv_bytes), "text/csv")}
        data = {"symbol": "XAUUSD", "timeframe": "5m"}
        imp_resp = api_client.post("/api/v1/datasets/import", files=files, data=data)
        dataset_id = imp_resp.json()["dataset_id"]

        # Preview
        prev_resp = api_client.get(f"/api/v1/datasets/{dataset_id}/preview?limit=2&offset=0")
        assert prev_resp.status_code == 200
        pdata = prev_resp.json()
        assert pdata["total_rows"] == 3
        assert pdata["limit"] == 2
        assert len(pdata["rows"]) == 2
        assert "open" in pdata["columns"]

    def test_get_dataset_exploration_success_and_404(
        self, api_client: TestClient, sample_csv_bytes: bytes
    ) -> None:
        # 404 test
        r_404 = api_client.get("/api/v1/datasets/DS_999999/exploration")
        assert r_404.status_code == 404

        # Import
        files = {"file": ("EURUSD_M5.csv", BytesIO(sample_csv_bytes), "text/csv")}
        data = {"symbol": "EURUSD", "timeframe": "5m"}
        imp_resp = api_client.post("/api/v1/datasets/import", files=files, data=data)
        dataset_id = imp_resp.json()["dataset_id"]

        # Exploration
        exp_resp = api_client.get(f"/api/v1/datasets/{dataset_id}/exploration")
        assert exp_resp.status_code == 200
        exp = exp_resp.json()
        assert exp["symbol"] == "EURUSD"
        assert exp["total_rows"] == 3
        assert "price_stats" in exp
        assert "return_stats" in exp
        assert "session_breakdown" in exp
        assert "market_regime_summary" in exp
        assert "date_coverage" in exp

    def test_end_to_end_workspace_import_delete_flow(
        self, api_client: TestClient, sample_csv_bytes: bytes
    ) -> None:
        # 1. Health check initially empty
        h1 = api_client.get("/api/v1/datasets/health").json()
        assert h1["total_datasets"] == 0

        # 2. Import dataset
        files = {"file": ("GBPUSD_5M.csv", BytesIO(sample_csv_bytes), "text/csv")}
        data = {"symbol": "GBPUSD", "timeframe": "5m"}
        imp_resp = api_client.post("/api/v1/datasets/import", files=files, data=data)
        meta = imp_resp.json()
        dataset_id = meta["dataset_id"]

        # 3. Catalog list
        lst = api_client.get("/api/v1/datasets").json()
        assert len(lst) == 1
        assert lst[0]["dataset_id"] == dataset_id
        assert lst[0]["symbol"] == "GBPUSD"

        # 4. Delete dataset
        del_resp = api_client.delete(f"/api/v1/datasets/{dataset_id}")
        assert del_resp.status_code == 204

        # 5. Confirm list empty
        lst_after = api_client.get("/api/v1/datasets").json()
        assert len(lst_after) == 0
