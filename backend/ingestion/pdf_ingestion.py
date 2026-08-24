import asyncio
import os
import sys
from pathlib import Path

import pdfplumber
from langchain_text_splitters import RecursiveCharacterTextSplitter

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import get_settings
from core.source_ranker import (
    FILE_SOURCE_TYPES,
    FILE_ACCOUNT_SCOPE,
    RELIABILITY_RANKS,
    SOURCE_STATUS,
)

settings = get_settings()
from google import genai
from google.genai import types

_client = None

def get_client():
    global _client
    if _client is None:
        _client = genai.Client(api_key=settings.google_api_key)
    return _client

CHUNK_SIZE = 800
CHUNK_OVERLAP = 100


def extract_pdf_text(pdf_path: str) -> str:
    with pdfplumber.open(pdf_path) as pdf:
        return "\n".join(
            page.extract_text() or "" for page in pdf.pages
        )


def chunk_text(text: str, source_file: str) -> list[dict]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        length_function=len,
    )
    chunks = splitter.split_text(text)
    source_type = FILE_SOURCE_TYPES.get(source_file, "guide")
    return [
        {
            "content": chunk,
            "source_file": source_file,
            "source_type": source_type,
            "source_status": SOURCE_STATUS.get(source_type, "current"),
            "reliability_rank": RELIABILITY_RANKS.get(source_type, 3),
            "account_scope": FILE_ACCOUNT_SCOPE.get(source_file),
            "chunk_index": i,
        }
        for i, chunk in enumerate(chunks)
    ]


async def ingest_pdfs(conn):
    data_dir = Path(settings.data_dir)
    pdf_files = [f for f in FILE_SOURCE_TYPES.keys()]
    total_chunks = 0

    for pdf_file in pdf_files:
        pdf_path = data_dir / pdf_file
        if not pdf_path.exists():
            print(f"  [SKIP] {pdf_file} not found at {pdf_path}")
            continue

        print(f"  [PDF] Processing {pdf_file}...")
        text = extract_pdf_text(str(pdf_path))
        chunks = chunk_text(text, pdf_file)

        # Embed all chunks in one batch using Gemini's gemini-embedding-2
        client = get_client()
        response = client.models.embed_content(
            model="models/gemini-embedding-2",
            contents=[c["content"] for c in chunks],
            config=types.EmbedContentConfig(output_dimensionality=384)
        )
        embeddings = [emb.values for emb in response.embeddings]

        for chunk, embedding in zip(chunks, embeddings):
            # asyncpg can't auto-serialize a Python list to pgvector.
            # Pass embedding as a string '[x1,x2,...]' and cast in SQL.
            vec_str = "[" + ",".join(str(x) for x in embedding) + "]"
            await conn.execute(
                """
                INSERT INTO doc_chunks
                    (content, embedding, source_file, source_type,
                     source_status, reliability_rank, account_scope, chunk_index)
                VALUES ($1, $2::vector, $3, $4, $5, $6, $7, $8)
                ON CONFLICT (source_file, chunk_index) DO NOTHING
                """,
                chunk["content"],
                vec_str,
                chunk["source_file"],
                chunk["source_type"],
                chunk["source_status"],
                chunk["reliability_rank"],
                chunk["account_scope"],
                chunk["chunk_index"],
            )
        total_chunks += len(chunks)
        print(f"  [PDF] {pdf_file} -> {len(chunks)} chunks embedded")

    print(f"  [PDF] Total chunks ingested: {total_chunks}")
