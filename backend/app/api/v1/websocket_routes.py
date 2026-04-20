from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from app.core.websocket import ws_manager
import structlog

router = APIRouter(tags=["WebSocket"])
logger = structlog.get_logger()


@router.websocket("/ws/transactions/live")
async def live_transactions(
    websocket: WebSocket,
    room: str = Query("global"),
):
    await ws_manager.connect(websocket, room)
    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket, room)
    except Exception as e:
        logger.warning("ws_error", error=str(e))
        ws_manager.disconnect(websocket, room)
