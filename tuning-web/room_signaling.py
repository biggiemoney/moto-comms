"""Two-rider WebRTC signaling for the browser pilot.

Audio flows directly between browsers. This module only relays SDP and ICE.
Room membership is in memory and is limited to one server process.
"""
import asyncio
import re
import secrets

from fastapi import WebSocket, WebSocketDisconnect


rooms: dict[str, dict[str, WebSocket]] = {}
rooms_lock = asyncio.Lock()
ROOM_CODE = re.compile(r"^[A-Z0-9]{4,8}$")


async def room_socket(ws: WebSocket, code: str) -> None:
    await ws.accept()
    code = code.upper()
    if not ROOM_CODE.fullmatch(code):
        await ws.send_json({"type": "error", "message": "Use a 4–8 character room code."})
        await ws.close(code=1008)
        return

    rider_id = secrets.token_hex(4)
    async with rooms_lock:
        members = rooms.setdefault(code, {})
        if len(members) >= 2:
            full = True
            other = None
        else:
            full = False
            other = next(iter(members.values()), None)
            members[rider_id] = ws
    if full:
        await ws.send_json({"type": "error", "message": "This room already has two riders."})
        await ws.close(code=1008)
        return

    try:
        await ws.send_json({"type": "joined", "code": code, "riders": 2 if other else 1})
        if other:
            await other.send_json({"type": "peer_joined"})
        while True:
            message = await ws.receive_json()
            if not isinstance(message, dict):
                continue
            if message.get("type") == "route":
                destination = message.get("destination")
                if not isinstance(destination, str) or not 2 <= len(destination.strip()) <= 180:
                    await ws.send_json({"type": "error", "message": "Enter a destination under 180 characters."})
                    continue
                destination = destination.strip()
                async with rooms_lock:
                    peers = rooms.get(code, {})
                    targets = [socket for pid, socket in peers.items() if pid != rider_id]
                delivered = 0
                for target in targets:
                    try:
                        await target.send_json({"type": "route", "destination": destination})
                        delivered += 1
                    except RuntimeError:
                        pass
                await ws.send_json({"type": "route_sent", "destination": destination, "recipients": delivered})
                continue
            if message.get("type") not in ("offer", "answer", "candidate"):
                continue
            if len(str(message)) > 30000:
                continue
            async with rooms_lock:
                peers = rooms.get(code, {})
                target = next((socket for pid, socket in peers.items() if pid != rider_id), None)
            if target:
                await target.send_json(message)
    except (WebSocketDisconnect, RuntimeError, ValueError):
        pass
    finally:
        async with rooms_lock:
            members = rooms.get(code, {})
            members.pop(rider_id, None)
            target = next(iter(members.values()), None)
            if not members:
                rooms.pop(code, None)
        if target:
            try:
                await target.send_json({"type": "peer_left"})
            except RuntimeError:
                pass
