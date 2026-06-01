from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status
from jose import JWTError
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.deps import ensure_project_access, get_project_or_404
from app.logging_config import get_logger
from app.models import User
from app.redis_client import is_token_blacklisted
from app.security import decode_token
from app.services.ws_manager import ws_manager

router = APIRouter(tags=["websocket"])
logger = get_logger("taskflow.ws")


def _authenticate_ws(token: str, db: Session) -> User:
    try:
        payload = decode_token(token)
        if payload.get("type") != "access":
            raise ValueError("Invalid token type")
        jti = payload.get("jti")
        if jti and is_token_blacklisted(jti):
            raise ValueError("Token revoked")
        user = db.get(User, int(payload["sub"]))
        if user is None:
            raise ValueError("User not found")
        return user
    except (JWTError, KeyError, ValueError) as exc:
        raise ValueError("Authentication failed") from exc


@router.websocket("/ws/projects/{project_id}")
async def project_ws(websocket: WebSocket, project_id: int, token: str = Query(...)):
    client_ip = websocket.client.host if websocket.client else "unknown"
    db = SessionLocal()
    user = None
    try:
        user = _authenticate_ws(token, db)
        project = get_project_or_404(project_id, db)
        ensure_project_access(project, user, db)
    except ValueError:
        logger.warning("WS 鉴权失败 project=%s ip=%s", project_id, client_ip)
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        db.close()
        return
    finally:
        db.close()

    await ws_manager.connect(project_id, websocket)
    logger.info("WS 连接 project=%s user=%s ip=%s", project_id, user.username, client_ip)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(project_id, websocket)
        logger.info("WS 断开 project=%s user=%s", project_id, user.username)
