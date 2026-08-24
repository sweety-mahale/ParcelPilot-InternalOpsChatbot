from typing import Optional
import asyncpg
from core.source_ranker import RANK_LABELS, RANK_DESCRIPTIONS

_model: Optional[object] = None


def get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        import torch
        import gc
        # Limit PyTorch threads and disable gradients to save RAM
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.set_grad_enabled(False)
        _model = SentenceTransformer("all-MiniLM-L6-v2")
        gc.collect()
    return _model


async def similarity_search(
    conn: asyncpg.Connection,
    query: str,
    top_k: int = 6,
    account_scope: Optional[str] = None,
    source_types: Optional[list[str]] = None,
) -> list[dict]:
    """
    Perform cosine similarity search against doc_chunks.
    - account_scope=None → returns global docs + all agreement docs (ops use)
    - source_types → optional filter list (e.g. ["policy", "sop"])
    Results ordered: similarity DESC, reliability_rank ASC (most trusted first).
    """
    # Double-path strategy: attempt to use Hugging Face serverless API first
    # to avoid loading PyTorch / SentenceTransformer weights into Render's 512MB RAM!
    raw_embedding = None
    try:
        import httpx
        import os
        
        # Use token if configured, otherwise run unauthenticated
        headers = {}
        hf_token = os.getenv("HF_TOKEN")
        if hf_token:
            headers["Authorization"] = f"Bearer {hf_token}"
            
        url = "https://api-inference.huggingface.co/models/sentence-transformers/all-MiniLM-L6-v2"
        print("[HF API] Attempting to retrieve embedding from Hugging Face Inference API...", flush=True)
        response = httpx.post(url, json={"inputs": query}, headers=headers, timeout=5.0)
        
        if response.status_code == 200:
            res_data = response.json()
            if isinstance(res_data, list):
                # Handle 2D list response format if Hugging Face wraps it
                if len(res_data) > 0 and isinstance(res_data[0], list):
                    raw_embedding = res_data[0]
                else:
                    raw_embedding = res_data
                
                # Verify dimensions (all-MiniLM-L6-v2 is 384 dimensions)
                if not isinstance(raw_embedding, list) or len(raw_embedding) != 384:
                    print(f"[HF API] Mismatch dimension/type: {type(raw_embedding)} len={len(raw_embedding) if isinstance(raw_embedding, list) else 'N/A'}", flush=True)
                    raw_embedding = None
        else:
            print(f"[HF API] Non-200 response: {response.status_code} - {response.text}", flush=True)
    except Exception as e:
        print(f"[HF API] Error during Hugging Face API call: {e}", flush=True)

    # Fallback to local PyTorch model if API failed or returned invalid data
    if raw_embedding is None:
        print("[HF API Fallback] Loading local PyTorch model...", flush=True)
        import torch
        import gc
        
        gc.collect()
        model = get_model()
        
        with torch.no_grad():
            raw_embedding = model.encode(
                query,
                batch_size=1,
                show_progress_bar=False,
                convert_to_numpy=True
            ).tolist()
            
        gc.collect()
        print("[HF API Fallback] Successfully encoded query locally using PyTorch.", flush=True)
        
    # asyncpg can't auto-serialize a Python list to pgvector — pass as string
    vec_str = "[" + ",".join(str(x) for x in raw_embedding) + "]"

    conditions = []
    params: list = [vec_str, top_k]
    p = 3

    if account_scope is not None:
        conditions.append(f"(account_scope IS NULL OR account_scope = ${p})")
        params.append(account_scope)
        p += 1

    if source_types:
        placeholders = ",".join(f"${p + i}" for i in range(len(source_types)))
        conditions.append(f"source_type IN ({placeholders})")
        params.extend(source_types)
        p += len(source_types)

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

    rows = await conn.fetch(
        f"""
        SELECT
            id,
            content,
            source_file,
            source_type,
            source_status,
            reliability_rank,
            account_scope,
            1 - (embedding <=> $1::vector) AS similarity
        FROM doc_chunks
        {where}
        ORDER BY embedding <=> $1::vector ASC, reliability_rank ASC
        LIMIT $2
        """,
        *params,
    )

    return [
        {
            "id": r["id"],
            "content": r["content"],
            "source_file": r["source_file"],
            "source_type": r["source_type"],
            "source_status": r["source_status"],
            "reliability_rank": r["reliability_rank"],
            "reliability_label": RANK_LABELS.get(r["reliability_rank"], "UNKNOWN"),
            "reliability_description": RANK_DESCRIPTIONS.get(r["reliability_rank"], ""),
            "account_scope": r["account_scope"],
            "similarity": round(float(r["similarity"]), 4),
            "is_deprecated": r["source_status"] == "deprecated",
            "is_historical": r["source_status"] == "historical",
        }
        for r in rows
    ]
