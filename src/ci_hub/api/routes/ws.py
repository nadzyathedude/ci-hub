"""WebSocket endpoint for real-time agent progress streaming."""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

router = APIRouter()

# Active WebSocket connections
_connections: set[WebSocket] = set()


async def broadcast(event: dict) -> None:
    """Broadcast an event to all connected WebSocket clients."""
    data = json.dumps(event, default=str)
    disconnected = set()
    for ws in _connections:
        try:
            await ws.send_text(data)
        except Exception:
            disconnected.add(ws)
    _connections -= disconnected


@router.websocket("/ws/events")
async def websocket_events(websocket: WebSocket):
    await websocket.accept()
    _connections.add(websocket)
    log.info("ws_connected", total=len(_connections))

    try:
        while True:
            # Keep connection alive, handle client messages if needed
            data = await websocket.receive_text()
            # Echo back for ping/pong
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        _connections.discard(websocket)
        log.info("ws_disconnected", total=len(_connections))
