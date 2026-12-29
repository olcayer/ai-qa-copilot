"""Exercise the private dashboard through an existing Session Manager tunnel."""
import json
from urllib.request import Request, urlopen

from websockets.sync.client import connect

ORIGIN = "http://127.0.0.1:13001"


def get(path, data=None):
    request = Request(ORIGIN + path, data=data, headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=10) as response:
        assert response.status == 200
        return response.read()


assert b"Live QA Assistant" in get("/")
assert json.loads(get("/api/v1/requirements"))["total"] == 9
result = json.loads(get("/api/v1/recommendations", b'{"requirement_id":"REQ-001"}'))
assert result["method"] == "keyword" and result["matches"]
print("PASS dashboard, requirements and keyword REST")
with connect(ORIGIN.replace("http:", "ws:") + "/api/v1/live/ws", origin=ORIGIN,
             open_timeout=10, close_timeout=4) as ws:
    ws.send("start")
    started = json.loads(ws.recv(timeout=8))
    assert started["type"] == "started" and not started["enabled"] and not started["voice"]
    ws.send('{"type":"stop"}')
    assert list(ws) == [] and ws.close_code == 1000
print("PASS Redis-backed WebSocket start/stop with live AI disabled")
