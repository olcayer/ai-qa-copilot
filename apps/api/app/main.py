from uuid import uuid4

import psycopg
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .routes.catalog import router

app = FastAPI(title="AI QA Copilot")
app.include_router(router)


@app.middleware("http")
async def request_id(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Request-ID"] = str(uuid4())
    return response


@app.exception_handler(psycopg.Error)
async def unavailable(request, error):
    return JSONResponse({"detail": "catalog_unavailable"}, status_code=503)


@app.get("/health/live")
def live():
    return {"status": "alive"}
