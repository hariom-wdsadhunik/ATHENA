"""WebSocket event manager for ATHENA Interactive Research Workspace (ENG-21, ENG-32).

Manages WebSocket connection pools, heartbeats, broadcast events, and enforces
connection limits (max 5 per client, max 15 total).
"""

import json
import threading
from datetime import UTC, datetime
from typing import Any

from fastapi import WebSocket

from athena.workspace.server.config import get_ws_max_per_client, get_ws_max_total


class WebSocketManager:
    """Manages active WebSocket client connections, connection limits, and event broadcasting."""

    def __init__(self) -> None:
        self.active_connections: list[WebSocket] = []
        self.client_counts: dict[str, int] = {}
        self._lock = threading.Lock()

    def can_connect(self, client_key: str) -> tuple[bool, str]:
        """Check whether a new connection from client_key can be accepted."""
        max_total = get_ws_max_total()
        max_per_client = get_ws_max_per_client()
        with self._lock:
            if len(self.active_connections) >= max_total:
                return False, f"Maximum total WebSocket connections ({max_total}) reached"
            if self.client_counts.get(client_key, 0) >= max_per_client:
                return False, f"Maximum connections per client ({max_per_client}) reached"
            return True, ""

    async def connect(self, websocket: WebSocket, client_key: str = "default") -> None:
        """Accept new WebSocket client connection and register tracking."""
        await websocket.accept()
        with self._lock:
            self.active_connections.append(websocket)
            self.client_counts[client_key] = self.client_counts.get(client_key, 0) + 1

    def disconnect(self, websocket: WebSocket, client_key: str | None = None) -> None:
        """Remove disconnected WebSocket client connection and update counters."""
        with self._lock:
            if websocket in self.active_connections:
                self.active_connections.remove(websocket)
            if client_key and client_key in self.client_counts:
                self.client_counts[client_key] -= 1
                if self.client_counts[client_key] <= 0:
                    del self.client_counts[client_key]

    def reset(self) -> None:
        """Clear all tracked connections (used for testing)."""
        with self._lock:
            self.active_connections.clear()
            self.client_counts.clear()

    async def broadcast_event(self, event_type: str, payload: dict[str, Any]) -> None:
        """Broadcast a JSON event message to all connected clients."""
        event_message = {
            "event_type": event_type,
            "timestamp_utc": datetime.now(tz=UTC).isoformat(),
            "payload": payload,
        }
        text_data = json.dumps(event_message)

        disconnected: list[WebSocket] = []
        with self._lock:
            connections = list(self.active_connections)

        for connection in connections:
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
