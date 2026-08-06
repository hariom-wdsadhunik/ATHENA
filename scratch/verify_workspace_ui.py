"""Verification script for ATHENA Interactive Research Workspace (ENG-21).

Verifies static assets delivery, WebSocket ping/pong event stream, and REST routes.
"""

from pathlib import Path

from fastapi.testclient import TestClient

from athena.workspace.server.app import create_workspace_app
from athena.workspace.server.dependencies import reset_workspace_context


def main() -> None:
    print("=" * 80)
    print("  ATHENA Interactive Research Workspace (ENG-21) Verification")
    print("=" * 80)

    reset_workspace_context()
    tmp_path = Path("artifacts/verify_ui_tmp")
    tmp_path.mkdir(parents=True, exist_ok=True)

    app = create_workspace_app(root_dir=tmp_path)
    client = TestClient(app)

    # 1. Test Static Asset Delivery
    print("\n[1] Testing Static File Delivery...")
    res_html = client.get("/")
    assert res_html.status_code == 200, f"HTML returned {res_html.status_code}"
    assert "ATHENA Quantitative Research Workspace" in res_html.text
    print("  index.html: OK")

    res_css = client.get("/css/workspace.css")
    assert res_css.status_code == 200, f"CSS returned {res_css.status_code}"
    print("  css/workspace.css: OK")

    res_js = client.get("/js/app.js")
    assert res_js.status_code == 200, f"JS returned {res_js.status_code}"
    print("  js/app.js: OK")

    # 2. Test WebSocket Endpoint
    print("\n[2] Testing WebSocket Ping/Pong Stream...")
    with client.websocket_connect("/ws/events") as ws:
        ws.send_text("ping")
        resp = ws.receive_text()
        assert resp == "pong", f"Expected 'pong', got '{resp}'"
        print("  ws://localhost:8000/ws/events ping/pong: OK")

    # 3. Test Core REST Endpoints
    print("\n[3] Testing Core Workspace REST Routes...")
    assert client.get("/api/v1/catalog/records").status_code == 200
    assert client.get("/api/v1/knowledge/graph").status_code == 200
    assert client.get("/api/v1/director/status").status_code == 200
    print("  Catalog, Knowledge Graph, Director REST routes: OK")

    print("\n" + "=" * 80)
    print("  ALL ENG-21 Interactive Research Workspace verifications PASSED!")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    main()
