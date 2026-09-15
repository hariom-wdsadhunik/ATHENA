"""Unit Tests for Dataset Management REST API Routes (tests/unit/test_dataset_api.py)."""

from collections.abc import Generator
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from athena.workspace.server.app import create_workspace_app
from athena.workspace.server.routes import datasets as datasets_route_module


@pytest.fixture
def api_client(tmp_path: Path) -> Generator[TestClient, None, None]:
    """Fixture providing FastAPI TestClient isolated in a temporary directory."""
    temp_datasets_dir = tmp_path / "api_test_datasets"
    temp_datasets_dir.mkdir(parents=True, exist_ok=True)

    # Re-initialize DatasetService in datasets route module with isolated directory
    orig_service = datasets_route_module.service
    datasets_route_module.service = datasets_route_module.DatasetService(base_dir=temp_datasets_dir)

    app = create_workspace_app(root_dir=tmp_path)
    try:
        yield TestClient(app)
    finally:
        datasets_route_module.service = orig_service


@pytest.fixture
def sample_csv_bytes() -> bytes:
    """Fixture returning sample MT5 CSV byte content."""
    lines = [
        "<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\t<TICKVOL>\t<VOL>\t<SPREAD>\n",
        "2026.01.01\t10:00:00\t1.0850\t1.0860\t1.0845\t1.0855\t150\t150000\t10\n",
        "2026.01.01\t10:05:00\t1.0855\t1.0870\t1.0850\t1.0865\t200\t200000\t10\n",
        "2026.01.01\t10:10:00\t1.0865\t1.0880\t1.0860\t1.0875\t180\t180000\t10\n",
    ]
    return "".join(lines).encode("utf-8")


class TestDatasetRESTAPI:
    """Comprehensive REST API test suite for ATHENA v3 Dataset Platform endpoints."""

    def test_list_datasets_empty(self, api_client: TestClient) -> None:
        response = api_client.get("/api/v1/datasets")
        assert response.status_code == 200
        assert response.json() == []

    def test_import_dataset_multipart_upload_success(
        self, api_client: TestClient, sample_csv_bytes: bytes
    ) -> None:
        files = {"file": ("EURUSD_M5.csv", BytesIO(sample_csv_bytes), "text/csv")}
        data = {
            "symbol": "EURUSD",
            "timeframe": "5m",
            "asset_class": "forex",
            "broker": "MetaTrader 5",
            "timezone": "UTC",
            "notes": "API test upload",
        }

        response = api_client.post("/api/v1/datasets/import", files=files, data=data)
        assert response.status_code == 201
        meta = response.json()
        assert meta["dataset_id"].startswith("DS_")
        assert meta["symbol"] == "EURUSD"
        assert meta["timeframe"] == "5m"
        assert meta["rows"] == 3

    def test_import_invalid_file_format_returns_400(self, api_client: TestClient) -> None:
        files = {"file": ("invalid.pdf", BytesIO(b"dummy pdf content"), "application/pdf")}
        data = {"symbol": "EURUSD", "timeframe": "5m"}
        response = api_client.post("/api/v1/datasets/import", files=files, data=data)
        assert response.status_code == 400
        assert "Invalid file format" in response.json()["detail"]

    def test_import_empty_file_returns_400(self, api_client: TestClient) -> None:
        files = {"file": ("empty.csv", BytesIO(b""), "text/csv")}
        data = {"symbol": "EURUSD", "timeframe": "5m"}
        response = api_client.post("/api/v1/datasets/import", files=files, data=data)
        assert response.status_code == 400
        assert "file is empty" in response.json()["detail"]

    def test_get_dataset_metadata_and_404(
        self, api_client: TestClient, sample_csv_bytes: bytes
    ) -> None:
        # 1. 404 test
        resp_404 = api_client.get("/api/v1/datasets/DS_999999")
        assert resp_404.status_code == 404

        # 2. Import dataset
        files = {"file": ("EURUSD_M5.csv", BytesIO(sample_csv_bytes), "text/csv")}
        data = {"symbol": "EURUSD", "timeframe": "5m"}
        import_resp = api_client.post("/api/v1/datasets/import", files=files, data=data)
        dataset_id = import_resp.json()["dataset_id"]

        # 3. GET Metadata
        resp_200 = api_client.get(f"/api/v1/datasets/{dataset_id}")
        assert resp_200.status_code == 200
        meta = resp_200.json()
        assert meta["dataset_id"] == dataset_id
        assert meta["symbol"] == "EURUSD"

    def test_get_dataset_validation_and_404(
        self, api_client: TestClient, sample_csv_bytes: bytes
    ) -> None:
        resp_404 = api_client.get("/api/v1/datasets/DS_999999/validation")
        assert resp_404.status_code == 404

        files = {"file": ("EURUSD_M5.csv", BytesIO(sample_csv_bytes), "text/csv")}
        data = {"symbol": "EURUSD", "timeframe": "5m"}
        import_resp = api_client.post("/api/v1/datasets/import", files=files, data=data)
        dataset_id = import_resp.json()["dataset_id"]

        val_resp = api_client.get(f"/api/v1/datasets/{dataset_id}/validation")
        assert val_resp.status_code == 200
        val = val_resp.json()
        assert "health_score" in val
        assert val["duplicate_rows"] == 0

    def test_get_dataset_statistics_and_404(
        self, api_client: TestClient, sample_csv_bytes: bytes
    ) -> None:
        resp_404 = api_client.get("/api/v1/datasets/DS_999999/statistics")
        assert resp_404.status_code == 404

        files = {"file": ("EURUSD_M5.csv", BytesIO(sample_csv_bytes), "text/csv")}
        data = {"symbol": "EURUSD", "timeframe": "5m"}
        import_resp = api_client.post("/api/v1/datasets/import", files=files, data=data)
        dataset_id = import_resp.json()["dataset_id"]

        stat_resp = api_client.get(f"/api/v1/datasets/{dataset_id}/statistics")
        assert stat_resp.status_code == 200
        stats = stat_resp.json()
        assert stats["rows"] == 3
        assert stats["columns"] == 7
        assert stats["file_size"] > 0
        assert stats["parquet_size"] > 0
        assert stats["compression_ratio"] >= 0.0

    def test_delete_dataset_204_and_404(
        self, api_client: TestClient, sample_csv_bytes: bytes
    ) -> None:
        resp_404 = api_client.delete("/api/v1/datasets/DS_999999")
        assert resp_404.status_code == 404

        files = {"file": ("EURUSD_M5.csv", BytesIO(sample_csv_bytes), "text/csv")}
        data = {"symbol": "EURUSD", "timeframe": "5m"}
        import_resp = api_client.post("/api/v1/datasets/import", files=files, data=data)
        dataset_id = import_resp.json()["dataset_id"]

        del_resp = api_client.delete(f"/api/v1/datasets/{dataset_id}")
        assert del_resp.status_code == 204

        # Confirm deleted
        get_after = api_client.get(f"/api/v1/datasets/{dataset_id}")
        assert get_after.status_code == 404

    def test_platform_health_overview(
        self, api_client: TestClient, sample_csv_bytes: bytes
    ) -> None:
        # Empty health
        h1 = api_client.get("/api/v1/datasets/health")
        assert h1.status_code == 200
        assert h1.json()["total_datasets"] == 0

        # Import 2 datasets
        files1 = {"file": ("EURUSD_M5.csv", BytesIO(sample_csv_bytes), "text/csv")}
        data1 = {"symbol": "EURUSD", "timeframe": "5m"}
        api_client.post("/api/v1/datasets/import", files=files1, data=data1)

        files2 = {"file": ("GBPUSD_5M.csv", BytesIO(sample_csv_bytes), "text/csv")}
        data2 = {"symbol": "GBPUSD", "timeframe": "5m"}
        api_client.post("/api/v1/datasets/import", files=files2, data=data2)

        h2 = api_client.get("/api/v1/datasets/health")
        assert h2.status_code == 200
        health = h2.json()
        assert health["total_datasets"] == 2
        assert health["healthy_datasets"] == 2
        assert health["total_rows"] == 6
        assert health["average_health_score"] == 100.0
