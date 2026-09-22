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


class TestDatasetManagementUIAndStateRemediation:
    """10 focused tests verifying dataset UI rendering, states, selection, and contracts."""

    def test_dataset_list_rendering_contract(self, api_client: TestClient, sample_csv_bytes: bytes) -> None:
        """1. Test dataset list rendering contract and schema fields."""
        files = {"file": ("EURUSD_M5.csv", BytesIO(sample_csv_bytes), "text/csv")}
        data = {"symbol": "EURUSD", "timeframe": "5m"}
        imp_resp = api_client.post("/api/v1/datasets/import", files=files, data=data)
        assert imp_resp.status_code in (200, 201)

        resp = api_client.get("/api/v1/datasets")
        assert resp.status_code == 200
        items = resp.json()
        assert len(items) >= 1
        item = items[0]
        expected_keys = {
            "dataset_id", "dataset_name", "symbol", "asset_class",
            "timeframe", "rows", "health_score", "imported_at",
            "status", "research_eligible"
        }
        assert expected_keys.issubset(set(item.keys()))
        assert item["status"] == "AVAILABLE"
        assert isinstance(item["research_eligible"], bool)

    def test_corpus_count_dynamic_rendering_contract(self, api_client: TestClient) -> None:
        """2. Test corpus manifest endpoint and dynamic badge contract in UI."""
        resp = api_client.get("/api/v1/datasets/corpus")
        assert resp.status_code == 200
        manifest = resp.json()
        assert "total_intended" in manifest
        assert "available_count" in manifest
        assert "unavailable_count" in manifest
        assert "research_eligible_count" in manifest

        # UI script contains dynamic corpus button binding
        js_resp = api_client.get("/js/components/datasets.js")
        assert js_resp.status_code == 200
        assert "updateCorpusButtonBadge" in js_resp.text
        assert "${manifest.available_count}/${manifest.total_intended}" in js_resp.text

    def test_corpus_24_of_24_available_state(self) -> None:
        """3. Test 24/24 available state against live platform context."""
        from athena.datasets.service import DatasetService
        svc = DatasetService()
        manifest = svc.get_corpus_manifest()
        assert manifest.total_intended == 24
        assert manifest.available_count == 24
        assert manifest.unavailable_count == 0
        assert manifest.research_eligible_count == 24

    def test_empty_dataset_state_contract(self, api_client: TestClient) -> None:
        """4. Test zero-dataset empty state handling and UI container."""
        resp = api_client.get("/api/v1/datasets")
        assert resp.status_code == 200
        assert resp.json() == []

        js_resp = api_client.get("/js/components/datasets.js")
        assert js_resp.status_code == 200
        assert "dataset-empty-state" in js_resp.text
        assert "No datasets are currently registered in the catalog." in js_resp.text

    def test_api_failure_state_handling(self, api_client: TestClient) -> None:
        """5. Test API failure error state rendering with retry trigger in UI."""
        js_resp = api_client.get("/js/components/datasets.js")
        assert js_resp.status_code == 200
        assert "dataset-error-state" in js_resp.text
        assert "btn-retry-datasets" in js_resp.text
        assert "Failed to Load Datasets" in js_resp.text

    def test_malformed_response_handling(self, api_client: TestClient) -> None:
        """6. Test defensive handling for malformed or non-OK API response."""
        js_resp = api_client.get("/js/components/datasets.js")
        assert js_resp.status_code == 200
        assert "if (!dsRes.ok)" in js_resp.text
        assert "throw new Error" in js_resp.text
        assert "renderErrorState" in js_resp.text

    def test_dataset_selection_mechanism(self, api_client: TestClient, sample_csv_bytes: bytes) -> None:
        """7. Test dataset selection endpoint and inspector binding."""
        files = {"file": ("EURUSD_5M.csv", BytesIO(sample_csv_bytes), "text/csv")}
        imp_resp = api_client.post("/api/v1/datasets/import", files=files, data={"symbol": "EURUSD", "timeframe": "5m"})
        ds_id = imp_resp.json()["dataset_id"]

        detail_resp = api_client.get(f"/api/v1/datasets/{ds_id}")
        assert detail_resp.status_code == 200
        assert detail_resp.json()["dataset_id"] == ds_id

        # Verify UI attaches selection handler
        js_resp = api_client.get("/js/components/datasets.js")
        assert "selectDataset" in js_resp.text
        assert "btn-inspect" in js_resp.text
        assert "data-card-id" in js_resp.text

    def test_active_dataset_state_management(self, api_client: TestClient) -> None:
        """8. Test active dataset state contract and store persistence."""
        js_store = api_client.get("/js/store.js")
        assert js_store.status_code == 200
        assert "setActiveDataset" in js_store.text
        assert "athena_active_dataset_id" in js_store.text

        js_comp = api_client.get("/js/components/datasets.js")
        assert "btn-set-active" in js_comp.text
        assert "updateHeaderActiveBadge" in js_comp.text

    def test_research_eligibility_display(self, api_client: TestClient) -> None:
        """9. Test research eligibility badge display in dataset cards."""
        js_resp = api_client.get("/js/components/datasets.js")
        assert js_resp.status_code == 200
        assert "RESEARCH ELIGIBLE" in js_resp.text
        assert "INELIGIBLE" in js_resp.text
        assert "d.research_eligible" in js_resp.text

    def test_no_auto_selection_on_load(self, api_client: TestClient) -> None:
        """10. Test no auto-selection invariant on initial load."""
        js_store = api_client.get("/js/store.js")
        assert js_store.status_code == 200
        assert "this.activeDatasetId = localStorage.getItem('athena_active_dataset_id') || null;" in js_store.text

        index_resp = api_client.get("/")
        assert index_resp.status_code == 200
        assert "None Selected" in index_resp.text

    def test_frontend_scripts_syntax_and_compilation(self) -> None:
        """Regression test ensuring campaigns.js, datasets.js, and app.js have zero syntax errors."""
        import subprocess
        for script_name in ("components/campaigns.js", "components/datasets.js", "app.js", "store.js", "router.js"):
            script_path = Path("src/athena/workspace/static/js") / script_name
            assert script_path.exists(), f"{script_path} does not exist"
            res = subprocess.run(["node", "-c", str(script_path)], capture_output=True, text=True)
            assert res.returncode == 0, f"Syntax error in {script_name}: {res.stderr}"

