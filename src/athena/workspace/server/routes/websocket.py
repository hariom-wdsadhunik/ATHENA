"""FastAPI WebSocket route endpoint for ATHENA Workspace (ENG-21, ENG-32).

Endpoint:
  WS /ws/events — Real-time event stream subscription with zero trust validation and limits
"""

import hmac

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from athena.core.logging import get_logger
from athena.workspace.server.config import (
    get_tunnel_secret,
    is_loopback_address,
    is_valid_email,
)
from athena.workspace.server.events import get_ws_manager

logger = get_logger("athena.security.ws")
router = APIRouter(tags=["websocket"])


@router.websocket("/ws/events")
async def websocket_endpoint(websocket: WebSocket) -> None:
    """Async handler for WebSocket connection lifecycle, zero trust validation, and limits."""
    ws_manager = get_ws_manager()

    client_host = websocket.client.host if websocket.client else None
    if not is_loopback_address(client_host):
        logger.warning("ws_direct_non_loopback_rejected", client_ip=client_host)
        await websocket.close(code=1008, reason="Direct non-loopback access forbidden")
        return

    # Ingress secret inspection if provided
    tunnel_secret_header = websocket.headers.get("X-Athena-Tunnel-Secret")
    configured_secret = get_tunnel_secret()

    client_key: str = "local-host"
    if tunnel_secret_header is not None:
        if not configured_secret or not hmac.compare_digest(
            tunnel_secret_header.encode("utf-8"),
            configured_secret.encode("utf-8"),
        ):
            logger.warning("ws_invalid_tunnel_secret_rejected", client_ip=client_host)
            await websocket.close(code=1008, reason="Invalid ingress tunnel secret")
            return

        cf_email = websocket.headers.get("Cf-Access-Authenticated-User-Email")
        if not cf_email or not is_valid_email(cf_email):
            logger.warning("ws_invalid_cloudflare_email_rejected", client_ip=client_host)
            await websocket.close(code=1008, reason="Missing or invalid Cloudflare Access identity")
            return

        client_key = cf_email.strip()
    else:
        # Use client host for local connections
        client_key = f"local:{client_host or '127.0.0.1'}"

    # Check connection limits before accept()
    allowed, reason = ws_manager.can_connect(client_key)
    if not allowed:
        logger.warning("ws_connection_limit_exceeded", client_key=client_key, reason=reason)
        await websocket.close(code=1008, reason=reason)
        return

    await ws_manager.connect(websocket, client_key=client_key)
    try:
        while True:
            # Receive client ping or heartbeat message
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        ws_manager.disconnect(websocket, client_key=client_key)
