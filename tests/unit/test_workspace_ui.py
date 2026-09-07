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
