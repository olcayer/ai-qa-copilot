"""Run inside the backend container with Python on stdin. No EURI operations."""
import json
import os
from urllib.request import Request, urlopen

from websockets.sync.client import connect

from apps.api.app.catalog.store import read_catalog


def get(url):
    with urlopen(url, timeout=8) as response:
        assert response.status == 200
        return response.read()


assert os.getuid() != 0
assert json.loads(get("http://backend:8000/health/ready"))["cases"] == len(read_catalog()["cases"])
base = "http://frontend:3000"
assert b"Live QA Assistant" in get(base)
assert json.loads(get(base + "/api/v1/requirements"))["total"] == 9
assert get(base + "/api/v1/live/demo/five").startswith(b"\x89PNG")
search = Request(base + "/api/v1/recommendations", data=b'{"requirement_id":"REQ-001"}',
                 headers={"Content-Type": "application/json"})
assert json.loads(get(search))["matches"]
assert "approved" in json.loads(get(base + "/api/v1/requirements/REQ-001/coverage"))
print("PASS: non-root backend, PostgreSQL, dashboard, proxied REST and demo")
with connect("ws://frontend:3000/api/v1/live/ws", origin="http://127.0.0.1:3001",
             open_timeout=8, close_timeout=3) as ws:
    ws.send("start")
    assert json.loads(ws.recv(timeout=8))["type"] == "started"
    ws.send('{"type":"stop"}')
    assert list(ws) == [] and ws.close_code == 1000
print("PASS: WebSocket through frontend, Redis session start and stop")
