"""FastAPI WebSocket route endpoint for ATHENA Workspace (ENG-21).

Endpoint:
  WS /ws/events — Real-time event stream subscription
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from athena.workspace.server.events import get_ws_manager

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/events")
async def websocket_endpoint(websocket: WebSocket) -> None:
    """Async handler for WebSocket connection lifecycle and heartbeats."""
    ws_manager = get_ws_manager()
    await ws_manager.connect(websocket)
    try:
        while True:
            # Receive client ping or heartbeat message
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)
