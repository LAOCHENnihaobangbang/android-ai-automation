import json
import logging
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

logger = logging.getLogger(__name__)

router = APIRouter()


async def _get_task_engine():
    """Lazy import to avoid circular dependency."""
    from app.main import task_engine
    return task_engine


@router.websocket("/api/v1/ws/tasks/{task_id}")
async def task_websocket(ws: WebSocket, task_id: int):
    await ws.accept()
    engine = await _get_task_engine()

    if not engine:
        await ws.close(code=1011, reason="Task engine not initialized")
        return

    async def send_message(message: dict):
        try:
            await ws.send_text(json.dumps(message, ensure_ascii=False, default=str))
        except Exception:
            pass

    engine.register_ws(task_id, send_message)

    try:
        while True:
            data = await ws.receive_text()
            msg = json.loads(data)
            if msg.get("action") == "start":
                await engine.start_task(task_id)
            elif msg.get("action") == "stop":
                await engine.stop_task(task_id)
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.exception("WebSocket error for task %d", task_id)
    finally:
        engine.unregister_ws(task_id, send_message)
