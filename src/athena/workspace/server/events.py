"""WebSocket event manager for ATHENA Interactive Research Workspace (ENG-21).

Manages WebSocket connection pools, heartbeats, and broadcasts real-time
system events (trial completions, state machine transitions, approval requests).
"""

import json
from datetime import UTC, datetime
from typing import Any

from fastapi import WebSocket


class WebSocketManager:
    """Manages active WebSocket client connections and event broadcasting."""

    def __init__(self) -> None:
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        """Accept new WebSocket client connection."""
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        """Remove disconnected WebSocket client connection."""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast_event(self, event_type: str, payload: dict[str, Any]) -> None:
        """Broadcast a JSON event message to all connected clients."""
        event_message = {
            "event_type": event_type,
            "timestamp_utc": datetime.now(tz=UTC).isoformat(),
            "payload": payload,
        }
        text_data = json.dumps(event_message)

        disconnected: list[WebSocket] = []
        for connection in self.active_connections:
            try:
                await connection.send_text(text_data)
            except Exception:
                disconnected.append(connection)

        for conn in disconnected:
            self.disconnect(conn)


_GLOBAL_WS_MANAGER: WebSocketManager | None = None


def get_ws_manager() -> WebSocketManager:
    """Get global WebSocketManager singleton instance."""
    global _GLOBAL_WS_MANAGER
    if _GLOBAL_WS_MANAGER is None:
        _GLOBAL_WS_MANAGER = WebSocketManager()
    return _GLOBAL_WS_MANAGER
