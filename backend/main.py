"""
ParcelPilot Internal Ops AI Agent — FastAPI Application
"""
import sys
sys.stdout.reconfigure(line_buffering=True)
sys.stderr.reconfigure(line_buffering=True)

import os
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["VECLIB_MAXIMUM_THREADS"] = "1"
os.environ["NUMEXPR_NUM_THREADS"] = "1"

print("[DEBUG STARTUP] Main script loaded, importing dependencies...", flush=True)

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
    print("[DEBUG STARTUP] Lifespan starting up...", flush=True)
    logger.info("ParcelPilot backend starting up")
    dsn = settings.database_url.replace("postgresql+asyncpg://", "postgresql://")
    print(f"[DEBUG STARTUP] Connecting to database DSN: {dsn.split('@')[-1]}", flush=True)
    try:
        app.state.db_pool = await asyncpg.create_pool(
            dsn,
            min_size=2,
            max_size=10,
            statement_cache_size=0
        )
        print("[DEBUG STARTUP] Database connection pool created successfully!", flush=True)
    except Exception as e:
        print(f"[DEBUG STARTUP] FAILED to connect/create pool: {e}", flush=True)
        raise e
    yield
    print("[DEBUG STARTUP] Lifespan shutting down...", flush=True)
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
