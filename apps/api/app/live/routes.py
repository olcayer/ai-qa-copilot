"""Socket ownership is local to one connection. Redis stores only expiring counters."""
import asyncio
import base64
import json
import os
from contextlib import suppress
from uuid import uuid4

from anyio import move_on_after
from fastapi import APIRouter, HTTPException, Response, WebSocket, WebSocketDisconnect
from redis.asyncio import Redis
from redis.exceptions import RedisError

from . import provider
from .demo import QUESTIONS, STATES, screenshot

router = APIRouter(prefix="/api/v1/live")
ORIGINS = {"http://127.0.0.1:3000", "http://localhost:3000"}
TTL = 300
LIMIT = 6
PREFIX = "qa:live:"
# All windows share the allowance on this single-user localhost demo.
RESERVE = """
if redis.call('exists', KEYS[1]) == 0 then return -1 end
if tonumber(redis.call('get', KEYS[1])) >= tonumber(ARGV[1]) then return -2 end
if redis.call('exists', KEYS[2]) == 1 then return -3 end
if tonumber(redis.call('get', KEYS[3]) or '0') >= 12 then return -4 end
redis.call('set', KEYS[2], '1', 'EX', 5)
if redis.call('incr', KEYS[3]) == 1 then redis.call('expire', KEYS[3], 600) end
return redis.call('incr', KEYS[1])
"""


@router.get("/demo/{state}")
def demo(state: str):
    if state not in STATES:
        raise HTTPException(404)
    return Response(screenshot(state), media_type="image/png", headers={"Cache-Control": "no-store"})


def database():
    return Redis(host=os.getenv("REDIS_HOST", "127.0.0.1"), port=int(os.getenv("REDIS_PORT", "6380")),
                 socket_connect_timeout=1, socket_timeout=1)


def parse(message, last):
    if not isinstance(message, dict) or message.get("confirm") is not True:
        raise ValueError()
    action = message.get("type")
    if action == "analyse" and message.get("state") in STATES and message.get("question") in QUESTIONS:
        return action, (message["state"], message["question"])
    if action == "speak" and last and provider.voice_enabled():
        return action, (last,)
    if action == "voice" and provider.voice_enabled():
        clip = base64.b64decode(message["clip"], validate=True)
        if clip.startswith(b"\x1aE\xdf\xa3") and len(clip) <= 96000:
            return action, (clip,)
    raise ValueError()


async def operation(action, args):
    try:
        async with asyncio.timeout(25):
            if action == "analyse":
                return {"type": "guidance", "result": await provider.analyse(*args)}
            if action == "voice":
                return {"type": "command", "question": await provider.transcribe(*args)}
            return {"type": "speech", "audio": await provider.speak(*args)}
    except Exception:
        # Never forward or log provider bodies, media or credentials.
        return {"type": "error", "code": "provider_unavailable"}


async def serve(ws, db, key):
    await db.set(key, 0, ex=TTL)
    await ws.send_json({"type": "started", "seconds": TTL, "remaining": LIMIT,
                        "enabled": provider.enabled(), "voice": provider.voice_enabled()})
    last = None
    incoming = asyncio.create_task(ws.receive_text())
    job = None
    try:
        while True:
            pending = [incoming] + ([job] if job else [])
            done, _ = await asyncio.wait(pending, timeout=2, return_when=asyncio.FIRST_COMPLETED)
            if not await db.exists(key):
                raise TimeoutError
            if incoming in done:
                raw = incoming.result()
                if len(raw) > 130000:
                    raise ValueError()
                message = json.loads(raw)
                if message == {"type": "stop"}:
                    return
                incoming = asyncio.create_task(ws.receive_text())
                if job:
                    await ws.send_json({"type": "error", "code": "busy"})
                    continue
                if not provider.enabled():
                    await ws.send_json({"type": "error", "code": "disabled"})
                    continue
                action, args = parse(message, last)
                used = await db.eval(RESERVE, 3, key, PREFIX + "cooldown", PREFIX + "budget", LIMIT)
                if used == -1:
                    raise TimeoutError
                if used < 0:
                    await ws.send_json({"type": "error", "code": {
                        -2: "session_limit", -3: "cooldown", -4: "shared_limit"}[used]})
                    continue
                await ws.send_json({"type": "working", "remaining": LIMIT - used})
                job = asyncio.create_task(operation(action, args))
            if job in done:
                reply = job.result()
                if reply["type"] == "guidance":
                    last = reply["result"]["next"]
                await ws.send_json(reply)
                job = None
    finally:
        tasks = [incoming] + ([job] if job else [])
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


@router.websocket("/ws")
async def live(ws: WebSocket):
    if ws.headers.get("origin") not in ORIGINS:
        await ws.close(code=1008)
        return
    await ws.accept()
    key = PREFIX + "session:" + uuid4().hex
    async with database() as db:
        try:
            async with asyncio.timeout(8):
                if await ws.receive_text() != "start":
                    raise ValueError()
            async with asyncio.timeout(TTL):
                await serve(ws, db, key)
            await ws.close()
        except WebSocketDisconnect:
            pass
        except TimeoutError:
            await ws.close(code=4001, reason="expired")
        except RedisError:
            await ws.close(code=1011, reason="session unavailable")
        except (KeyError, ValueError, TypeError):
            await ws.close(code=1008, reason="invalid command")
        finally:
            with move_on_after(2, shield=True), suppress(RedisError):
                await db.delete(key)
