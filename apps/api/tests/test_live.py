import asyncio
import base64
import json
import os
from uuid import uuid4

import httpx2
import pytest
import redis
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from apps.api.app.live import provider, routes
from apps.api.app.main import app

client = TestClient(app)
path = "/api/v1/live/ws"
origin = {"origin": "http://127.0.0.1:3000"}
command = {"type": "analyse", "confirm": True, "state": "defect", "question": "next"}


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv("QA_ENABLE_LIVE", "1")
    monkeypatch.setenv("QA_ENABLE_VOICE", "1")
    monkeypatch.setenv("EURI_API_KEY", "mock")
    monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request",
                        lambda *a, **k: pytest.fail("Unexpected provider call"))


@pytest.fixture
def db(monkeypatch):
    if os.getenv("TEST_REDIS") != "1":
        pytest.skip("Set TEST_REDIS=1 for Docker Redis")
    prefix = "qa:test:" + uuid4().hex + ":"
    monkeypatch.setattr(routes, "PREFIX", prefix)
    with redis.Redis(host="127.0.0.1", port=int(os.getenv("REDIS_PORT", "6380"))) as conn:
        yield conn
        for key in conn.scan_iter(prefix + "*"):
            conn.delete(key)


def start(ws):
    ws.send_text("start")
    first = ws.receive_json()
    assert first["type"] == "started" and first["remaining"] == 6
    return first


def test_bad_origin_and_start():
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(path, headers={"origin": "https://example.org"}):
            pass
    with client.websocket_connect(path, headers=origin) as ws:
        ws.send_text("resume")
        assert ws.receive()["code"] == 1008


def test_demo_and_permissions(monkeypatch):
    assert client.get("/api/v1/live/demo/five").content.startswith(b"\x89PNG")
    assert client.get("/api/v1/live/demo/desktop").status_code == 404
    with pytest.raises(ValueError):
        routes.parse({**command, "confirm": False}, None)
    with pytest.raises(ValueError):
        routes.parse({**command, "state": "desktop"}, None)
    monkeypatch.setenv("QA_ENABLE_VOICE", "0")
    with pytest.raises(ValueError):
        routes.parse({"type": "speak", "confirm": True}, "next")


def test_outage(monkeypatch):
    async def offline(*a, **kw):
        raise redis.ConnectionError()
    monkeypatch.setattr(routes.Redis, "set", offline)
    monkeypatch.setattr(routes.Redis, "delete", offline)
    with client.websocket_connect(path, headers=origin) as ws:
        ws.send_text("start")
        assert ws.receive()["code"] == 1011


def test_stop_and_disabled(db, monkeypatch):
    monkeypatch.setenv("QA_ENABLE_LIVE", "0")
    with client.websocket_connect(path, headers=origin) as ws:
        assert not start(ws)["enabled"]
        ws.send_json(command)
        assert ws.receive_json()["code"] == "disabled"
        ws.send_json({"type": "stop"})
        assert ws.receive()["code"] == 1000
    assert not db.keys(routes.PREFIX + "session:*")


def test_expiry(db, monkeypatch):
    monkeypatch.setattr(routes, "TTL", 1)
    with client.websocket_connect(path, headers=origin) as ws:
        start(ws)
        assert ws.receive()["code"] == 4001
    assert not db.keys(routes.PREFIX + "session:*")


def test_provider_limits_and_failure(db, monkeypatch):
    async def reply(self, request, **kwargs):
        assert str(request.url) == provider.BASE_URL + "/chat/completions"
        body = json.loads(request.content)
        assert body["model"] == "gpt-4.1-mini"
        assert body["messages"][1]["content"][1]["image_url"]["url"].startswith("data:image/png;base64,")
        return httpx2.Response(503, json={"error": "sensitive body"})
    monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", reply)
    with client.websocket_connect(path, headers=origin) as ws:
        start(ws)
        ws.send_json(command)
        assert ws.receive_json()["remaining"] == 5
        assert ws.receive_json() == {"type": "error", "code": "provider_unavailable"}
        ws.send_json(command)
        assert ws.receive_json()["code"] == "cooldown"
        db.delete(routes.PREFIX + "cooldown")
        db.set(routes.PREFIX + "budget", 12, ex=60)
        ws.send_json(command)
        assert ws.receive_json()["code"] == "shared_limit"
        db.set(db.keys(routes.PREFIX + "session:*")[0], 6, ex=60)
        ws.send_json(command)
        assert ws.receive_json()["code"] == "session_limit"


def test_disconnect_cancels_request(db, monkeypatch):
    from threading import Event
    started, cancelled = Event(), Event()

    async def slow(*args):
        started.set()
        try:
            await asyncio.sleep(30)
        finally:
            cancelled.set()
    monkeypatch.setattr(provider, "analyse", slow)
    with client.websocket_connect(path, headers=origin) as ws:
        start(ws)
        ws.send_json(command)
        assert ws.receive_json()["type"] == "working"
        assert started.wait(2)
        ws.send_json(command)
        assert ws.receive_json()["code"] == "busy"
        ws.close()
    assert cancelled.wait(2)
    assert not db.keys(routes.PREFIX + "session:*")


def test_voice_and_vision(db, monkeypatch):
    async def reply(self, request, **kwargs):
        if request.url.path.endswith("/transcriptions"):
            return httpx2.Response(200, json={"text": "What looks wrong?"})
        if request.url.path.endswith("/speech"):
            assert "TC-003" in json.loads(request.content)["input"]
            return httpx2.Response(200, content=b"RIFFmock")
        content = json.dumps({"attempts": 5, "status": "Active"})
        return httpx2.Response(200, json={"choices": [{"message": {"content": content}}]})

    monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", reply)
    with client.websocket_connect(path, headers=origin) as ws:
        start(ws)
        def ask(body):
            db.delete(routes.PREFIX + "cooldown")
            ws.send_json({"confirm": True, **body})
            assert ws.receive_json()["type"] == "working"
            return ws.receive_json()
        clip = base64.b64encode(b"\x1aE\xdf\xa3mock").decode()
        assert ask({"type": "voice", "clip": clip})["question"] == "defect"
        assert ask(command)["result"]["classification"] == "Potential defect"
        assert ask({"type": "speak"})["type"] == "speech"
