"""Browser origins for the host development and loopback Compose ports."""
import os


def loopback(port):
    return {f"http://{host}:{port}" for host in ("127.0.0.1", "localhost")}


WEB_ORIGINS = loopback(os.getenv("WEB_PORT", "3000"))
WRITE_ORIGINS = WEB_ORIGINS | loopback(os.getenv("API_PORT", "8000")) | {None}
