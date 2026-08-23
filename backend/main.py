"""
ParcelPilot Internal Ops AI Agent — FastAPI Application
"""
import os
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["VECLIB_MAXIMUM_THREADS"] = "1"
os.environ["NUMEXPR_NUM_THREADS"] = "1"

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import asyncpg
from config import get_settings
from routers import auth, chat, ops

# Structured logging
logging.basicConfig(
    level=logging.INFO,
    format='{"time": "%(asctime)s", "level": "%(levelname)s", "module": "%(name)s", "msg": "%(message)s"}',
)
logger = logging.getLogger("parcelpilot")

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("ParcelPilot backend starting up")
    dsn = settings.database_url.replace("postgresql+asyncpg://", "postgresql://")
    app.state.db_pool = await asyncpg.create_pool(
        dsn,
        min_size=2,
        max_size=10,
        statement_cache_size=0
    )
    yield
    logger.info("ParcelPilot backend shutting down")
    await app.state.db_pool.close()


app = FastAPI(
    title="ParcelPilot Internal Ops Agent",
    description="AI-powered internal operations assistant for ParcelPilot support staff",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — allow frontend origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(ops.router)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "parcelpilot-ops-agent"}


@app.get("/")
async def root():
    return {
        "service": "ParcelPilot Internal Ops Agent",
        "version": "1.0.0",
        "docs": "/docs",
    }
