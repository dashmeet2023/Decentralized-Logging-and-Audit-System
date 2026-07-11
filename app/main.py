"""
Application entry point.

Run with:
    uvicorn app.main:app --reload
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.registry import initialise_nodes
from app.router import router
from app.scheduler import start_scheduler, stop_scheduler

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Lifespan (startup / shutdown)
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    logger.info("Starting Decentralised Audit Logging Service …")
    initialise_nodes()
    start_scheduler()
    yield
    logger.info("Shutting down …")
    stop_scheduler()


# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Decentralised Audit Logging Service",
    description=(
        "A tamper-evident audit log backed by a SHA-256 hash chain, "
        "replicated across multiple independent storage nodes. "
        "Any edit, deletion, or reordering of past entries is "
        "programmatically detectable via GET /logs/verify."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


# ---------------------------------------------------------------------------
# Root redirect
# ---------------------------------------------------------------------------

@app.get("/", include_in_schema=False)
async def root():  # type: ignore[return]
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/docs")
