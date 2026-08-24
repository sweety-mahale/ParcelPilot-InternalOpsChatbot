"""
Idempotent ingestion entry point.
Run: python -m ingestion.run_ingestion
"""
import os
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["VECLIB_MAXIMUM_THREADS"] = "1"
os.environ["NUMEXPR_NUM_THREADS"] = "1"

import asyncio
import sys
from pathlib import Path

import asyncpg

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import get_settings
from ingestion.pdf_ingestion import ingest_pdfs
from ingestion.xlsx_ingestion import ingest_excel

settings = get_settings()


async def run():
    # Connect directly with asyncpg for raw COPY-style inserts (faster)
    dsn = settings.database_url.replace("postgresql+asyncpg://", "postgresql://")
    conn = await asyncpg.connect(dsn, statement_cache_size=0)
    try:
        print("[Ingestion] Starting data ingestion...")

        print("[Ingestion] Truncating doc_chunks table...")
        await conn.execute("TRUNCATE TABLE doc_chunks RESTART IDENTITY CASCADE;")

        print("[Ingestion] Phase 1: Excel -> Postgres structured tables")
        await ingest_excel(conn)

        print("[Ingestion] Phase 2: PDFs -> pgvector embeddings")
        await ingest_pdfs(conn)

        print("[Ingestion] Done. Ingestion complete.")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(run())
