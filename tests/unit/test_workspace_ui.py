"""Unit & Integration tests for ATHENA Interactive Research Workspace (ENG-21).

Tests:
  - WebSocket event streaming (/ws/events)
  - Static asset serving (index.html, workspace.css, app.js)
  - WebSocketManager event broadcasting
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from athena.workspace.server.app import create_workspace_app
from athena.workspace.server.dependencies import reset_workspace_context
from athena.workspace.server.events import WebSocketManager, get_ws_manager


@pytest.fixture(autouse=True)
def _reset_ctx(tmp_path: Path) -> None:
    reset_workspace_context()


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    app = create_workspace_app(root_dir=tmp_path)
    return TestClient(app)


class TestStaticAssets:
    def test_health_check_endpoint(self, client: TestClient) -> None:
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["version"] == "2.0.0"
        assert "experiments_count" in data

    def test_index_html_endpoint(self, client: TestClient) -> None:
        response = client.get("/")
        assert response.status_code == 200
        assert "ATHENA Quantitative Research Workspace" in response.text
        assert "id=\"app-content\"" in response.text

    def test_css_asset_endpoint(self, client: TestClient) -> None:
        response = client.get("/css/workspace.css")
        assert response.status_code == 200
        assert "--color-athena-bg" in response.text

    def test_js_app_asset_endpoint(self, client: TestClient) -> None:
        response = client.get("/js/app.js")
        assert response.status_code == 200
        assert "class WorkspaceApp" in response.text

    def test_js_store_asset_endpoint(self, client: TestClient) -> None:
        response = client.get("/js/store.js")
        assert response.status_code == 200
        assert "export class WorkspaceStore" in response.text

    def test_js_shortcuts_asset_endpoint(self, client: TestClient) -> None:
        response = client.get("/js/shortcuts.js")
        assert response.status_code == 200
        assert "export class ShortcutManager" in response.text

    def test_js_api_client_asset_endpoint(self, client: TestClient) -> None:
        response = client.get("/js/api_client.js")
        assert response.status_code == 200
        assert "export const api" in response.text
        assert "export { AthenaApiClient }" in response.text

    def test_js_ws_asset_endpoint(self, client: TestClient) -> None:
        response = client.get("/js/ws.js")
        assert response.status_code == 200
        assert "subscribe(fn)" in response.text

    def test_cleaned_placeholder_components_served(self, client: TestClient) -> None:
        components = [
            ("comparison.js", "renderComparisonView", "EXP_0001 (MeanReversion)"),
            ("compute.js", "renderComputeView", "Total Trial Capacity"),
            ("reports.js", "renderReportsView", "DSR = PSR(SR*, N"),
            ("artifacts.js", "renderArtifactsView", "artifacts/catalog/registry.json"),
            ("progress.js", "renderProgressView", "[INFO] Subscribed to ws://localhost:8000/ws/events"),
            ("search.js", "renderSearchView", "Type a query above or press"),
        ]
        for filename, expected_fn, forbidden_fake in components:
            resp = client.get(f"/js/components/{filename}")
            assert resp.status_code == 200, f"Failed to serve {filename}"
            assert expected_fn in resp.text, f"{expected_fn} not found in {filename}"
            assert forbidden_fake not in resp.text, f"Forbidden fake placeholder text still present in {filename}"

    def test_index_navigation_cleaned(self, client: TestClient) -> None:
        response = client.get("/")
        assert response.status_code == 200
        # Unsupported compute tab removed from sidebar navigation
        assert 'href="#/compute"' not in response.text
        # Duplicate campaigns link removed (should only appear once in sidebar)
        assert response.text.count('href="#/campaigns"') == 1


class TestWebSocketManager:
    def test_ws_manager_singleton(self) -> None:
        wm1 = get_ws_manager()
        wm2 = get_ws_manager()
        assert wm1 is wm2

    def test_ws_manager_connect_disconnect(self) -> None:
        wm = WebSocketManager()
        assert len(wm.active_connections) == 0


class TestWebSocketRoute:
    def test_websocket_ping_pong(self, client: TestClient) -> None:
        with client.websocket_connect("/ws/events") as websocket:
            websocket.send_text("ping")
            data = websocket.receive_text()
            assert data == "pong"
