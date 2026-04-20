import json
import asyncio
from typing import Dict, Set
from fastapi import WebSocket
import structlog

logger = structlog.get_logger()


class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, Set[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, room: str = "global"):
        await websocket.accept()
        if room not in self.active_connections:
            self.active_connections[room] = set()
        self.active_connections[room].add(websocket)
        logger.info("websocket_connected", room=room, total=len(self.active_connections[room]))

    def disconnect(self, websocket: WebSocket, room: str = "global"):
        if room in self.active_connections:
            self.active_connections[room].discard(websocket)
        logger.info("websocket_disconnected", room=room)

    async def broadcast(self, message: dict, room: str = "global"):
        if room not in self.active_connections:
            return
        dead = set()
        payload = json.dumps(message)
        for connection in self.active_connections[room]:
            try:
                await connection.send_text(payload)
            except Exception:
                dead.add(connection)
        self.active_connections[room] -= dead

    async def broadcast_all(self, message: dict):
        for room in list(self.active_connections.keys()):
            await self.broadcast(message, room)


ws_manager = ConnectionManager()
