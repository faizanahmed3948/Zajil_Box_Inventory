"""
Tiny pub/sub broadcaster.

Channels are just collection names, e.g. "boxes", "orders",
"settings/business". Each client gets every channel its role is allowed to
read and filters locally for the ones it cares about, so there is no
per-client subscription bookkeeping.
"""
import asyncio
import json
from fastapi import WebSocket


class ConnectionManager:
    def __init__(self):
        self.active: dict[WebSocket, dict] = {}  # socket -> {"uid", "role"}
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket, uid: str, role: str):
        await ws.accept()
        async with self._lock:
            self.active[ws] = {"uid": uid, "role": role}

    async def disconnect(self, ws: WebSocket):
        async with self._lock:
            self.active.pop(ws, None)

    def set_role(self, uid: str, role: str):
        """Keep open connections in step when an admin changes someone's role."""
        for info in self.active.values():
            if info["uid"] == uid:
                info["role"] = role

    async def broadcast(self, payload: dict, admin_only: bool = False):
        message = json.dumps(payload)
        dead = []
        for ws, info in list(self.active.items()):
            if admin_only and info["role"] != "admin":
                continue
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        if dead:
            async with self._lock:
                for ws in dead:
                    self.active.pop(ws, None)


manager = ConnectionManager()
