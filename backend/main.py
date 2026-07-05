"""Backend entry point — Chat + Stats only."""
from __future__ import annotations
import sys
import uuid
import time
from pathlib import Path

_project_root = str(Path(__file__).resolve().parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from contextlib import asynccontextmanager
import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from backend.config import settings
from src.utils.logging import setup_logging
from loguru import logger
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from src.utils.metrics import HTTP_REQUESTS_TOTAL, HTTP_REQUEST_DURATION


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging(level=settings.log_level, log_file=settings.log_file)
    logger.info("MVP backend starting — Chat + Stats enabled")

    from src.stats.tracker import StatsTracker, set_global_tracker
    stats_dir = Path(_project_root) / "logs"
    stats_dir.mkdir(parents=True, exist_ok=True)
    set_global_tracker(StatsTracker(log_dir=str(stats_dir)))
    yield
    logger.info("MVP backend shutting down")


app = FastAPI(title="Agentic System MVP", version="0.5.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-API-Key", "Authorization"],
)


# ── Trace ID middleware ──
@app.middleware("http")
async def trace_middleware(request: Request, call_next):
    trace_id = request.headers.get("X-Trace-Id", uuid.uuid4().hex[:12])
    start = time.monotonic()

    # Bind trace_id to all subsequent loguru calls for this request
    with logger.contextualize(trace_id=trace_id):
        response: Response = await call_next(request)
        elapsed = time.monotonic() - start

        # Record Prometheus metrics
        HTTP_REQUESTS_TOTAL.labels(
            method=request.method, path=request.url.path, status=response.status_code
        ).inc()
        HTTP_REQUEST_DURATION.labels(
            method=request.method, path=request.url.path
        ).observe(elapsed)

        # Attach trace_id to response header
        response.headers["X-Trace-Id"] = trace_id
        return response


# ── API Key authentication middleware ──
@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    # Allow metrics, CORS preflight, and health check without auth
    if request.method == "OPTIONS" or request.url.path in ("/health", "/metrics"):
        return await call_next(request)

    api_key_required = settings.agent_api_key
    if not api_key_required:
        # Auth disabled — passthrough
        return await call_next(request)

    provided = request.headers.get("X-API-Key", "")
    if provided == api_key_required:
        return await call_next(request)

    return JSONResponse(
        status_code=401,
        content={"detail": "Missing or invalid API key. Set X-API-Key header."},
        headers={"WWW-Authenticate": "ApiKey"},
    )


@app.get("/health")
async def health():
    return {"status": "ok", "version": "0.5.0"}


@app.get("/metrics")
async def metrics():
    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST,
    )


from backend.api.chat import router as chat_router
from backend.api.stats import router as stats_router
app.include_router(chat_router)
app.include_router(stats_router)


if __name__ == "__main__":
    uvicorn.run("backend.main:app", host=settings.host, port=settings.port, reload=settings.debug)
