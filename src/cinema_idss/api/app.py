"""
FastAPI application entry point.

Mounts all routers and configures CORS for the React dev server.
"""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from cinema_idss import __version__
from cinema_idss.api.routers import (
    about,
    customer,
    decisions,
    evaluation,
    knowledge,
    manager,
    models,
    overview,
    pricing,
)

logging.basicConfig(level=logging.INFO)

app = FastAPI(
    title="Cinema IDSS API",
    description="Intelligent Decision Support System for Dynamic Cinema Ticket Pricing",
    version=__version__,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Manager console routers (pre-existing)
app.include_router(overview.router, prefix="/api")
app.include_router(pricing.router, prefix="/api")
app.include_router(decisions.router, prefix="/api")
app.include_router(evaluation.router, prefix="/api")
app.include_router(knowledge.router, prefix="/api")
app.include_router(about.router, prefix="/api")

# Phase B: booking website + manager console
app.include_router(customer.router, prefix="/api")
app.include_router(manager.router, prefix="/api")
app.include_router(models.router, prefix="/api")


@app.get("/api/health")
async def health():
    from cinema_idss.config import demo_today, is_demo_mode
    return {
        "status": "ok",
        "version": __version__,
        "demo_mode": is_demo_mode(),
        "demo_today": str(demo_today()),
    }


# Serve TMDB media (posters and backdrops) from local cache
_media_root = Path(__file__).parent.parent.parent.parent / "data" / "calibration" / "films"
if (_media_root / "posters").exists():
    app.mount("/media/posters", StaticFiles(directory=str(_media_root / "posters")), name="posters")
if (_media_root / "backdrops").exists():
    app.mount("/media/backdrops", StaticFiles(directory=str(_media_root / "backdrops")), name="backdrops")
