"""Backend entry point — Chat + Stats only."""
from __future__ import annotations
import sys
from pathlib import Path

_project_root = str(Path(__file__).resolve().parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from contextlib import asynccontextmanager
import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from backend.config import settings
from src.utils.logging import setup_logging
from loguru import logger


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


app = FastAPI(title="Agentic System MVP", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-API-Key", "Authorization"],
)


# ── API Key authentication middleware ──
@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    # Allow CORS preflight and health check without auth
    if request.method == "OPTIONS" or request.url.path == "/health":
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
    return {"status": "ok", "version": "0.2.0"}


from backend.api.chat import router as chat_router
from backend.api.stats import router as stats_router
app.include_router(chat_router)
app.include_router(stats_router)


if __name__ == "__main__":
    uvicorn.run("backend.main:app", host=settings.host, port=settings.port, reload=settings.debug)
