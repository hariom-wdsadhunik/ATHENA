# Chapter 17: WebSocket Real-Time Infrastructure

## 1. Purpose

### Problem Solved
Long-running quantitative operations—such as multi-hypothesis campaign execution, data validation, and autonomous director state transitions—require real-time status updates without inefficient HTTP polling loops.

The **WebSocket Real-Time Infrastructure** (`src/athena/workspace/server/websocket.py`) provides a high-performance event bus broadcasting live progress notifications to connected browser UI clients.

---

## 2. Architecture & File Structure

```
src/athena/workspace/server/
├── websocket.py            # WebSocket connection manager & ping/pong handler
└── static/js/
    └── ws.js               # Client-side WebSocket listener & auto-reconnect client
```

---

## 3. WebSocket Manager Implementation (`src/athena/workspace/server/websocket.py`)

```python
class WebSocketManager:
    """Singleton WebSocket connection manager broadcasting live event messages."""

    def __init__(self) -> None:
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, event_type: str, data: dict[str, Any]) -> None:
        """Broadcasts a JSON message payload to all connected WebSocket clients."""
        message = json.dumps({"event": event_type, "payload": data, "timestamp": datetime.now(UTC).isoformat()})
        for connection in list(self.active_connections):
            try:
                await connection.send_text(message)
            except Exception:
                self.disconnect(connection)

ws_manager = WebSocketManager()
```

---

## 4. Message Event Types

- **`ping` / `pong`**: Heartbeat connection check every 15 seconds.
- **`import_progress`**: Emitted during CSV dataset ingestion and validation (`pct: 20...100`).
- **`import_complete`**: Emitted when dataset registration finishes.
- **`campaign_progress`**: Emitted per completed experiment batch in a campaign.
- **`director_state_change`**: Emitted when the Director FSM transitions between states (`MONITORING` $\rightarrow$ `EXECUTING`).
- **`approval_required`**: Emitted when a high-risk action requires human approval sign-off.

---

## 5. Client-Side WebSocket Client (`src/athena/workspace/static/js/ws.js`)

Auto-reconnecting client establishing connection to `ws://127.0.0.1:8000/ws`:
```javascript
export class WorkspaceWSClient {
  connect() {
    this.ws = new WebSocket(`ws://${location.host}/ws`);
    this.ws.onmessage = (event) => {
      const msg = JSON.parse(event.data);
      if (msg.event === 'ping') this.ws.send(JSON.stringify({ event: 'pong' }));
      else this.notifyListeners(msg.event, msg.payload);
    };
    this.ws.onclose = () => setTimeout(() => this.connect(), 2000);
  }
}
```

---

## 6. Sequence Diagram: Real-Time Event Broadcast

```mermaid
sequenceDiagram
    autonumber
    participant UI as Browser SPA Client (ws.js)
    participant WS as WebSocket Route (/ws)
    participant Manager as WebSocketManager
    participant Director as Autonomous Director

    UI->>WS: Connect WebSocket (ws://localhost:8000/ws)
    WS->>Manager: connect(websocket)
    Director->>Manager: broadcast("director_state_change", {state: "GATE_WAITING"})
    Manager->>UI: Send JSON message {"event": "director_state_change", "payload": ...}
    UI->>UI: Update Header FSM Badge ("GATE_WAITING")
```

---

## 7. Knowledge Check (10 Questions)

1. What route endpoint handles WebSocket connections in ATHENA?
2. What class manages active WebSocket connections?
3. How is connection heartbeat handled between client and server?
4. What happens if a client connection drops during broadcast?
5. Name 5 standard WebSocket message event types in ATHENA.
6. How does the client `ws.js` handle connection loss?
7. Which WebSocket message event alerts the UI when human sign-off is required?
8. How are JSON event payloads structured?
9. Is external message broker middleware (like Redis) required for local WebSocket broadcast?
10. What unit test file tests WebSocket connection lifecycles?

---

## 8. Practical Exercises

### Exercise 17.1: Run WebSocket Unit Tests
Run `python -m pytest tests/unit/test_workspace_ui.py` to verify ping/pong heartbeats and WebSocket connect/disconnect lifecycles.
