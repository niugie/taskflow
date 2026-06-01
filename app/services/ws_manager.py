from fastapi import WebSocket


class ConnectionManager:
    def __init__(self):
        self._rooms: dict[int, set[WebSocket]] = {}

    async def connect(self, project_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        self._rooms.setdefault(project_id, set()).add(websocket)

    def disconnect(self, project_id: int, websocket: WebSocket) -> None:
        room = self._rooms.get(project_id)
        if room:
            room.discard(websocket)
            if not room:
                del self._rooms[project_id]

    async def broadcast(self, project_id: int, message: dict) -> None:
        room = self._rooms.get(project_id, set())
        dead: list[WebSocket] = []
        for ws in room:
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(project_id, ws)


ws_manager = ConnectionManager()
