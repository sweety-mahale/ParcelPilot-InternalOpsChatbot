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
    import torch
    import gc
    
    # Clean memory before starting PyTorch inference
    gc.collect()
    
    model = get_model()
    
    # Run PyTorch inference with absolute minimum memory allocation
    with torch.no_grad():
        raw_embedding = model.encode(
            query,
            batch_size=1,
            show_progress_bar=False,
            convert_to_numpy=True
        ).tolist()
        
    # Free temporary inference tensors immediately
    gc.collect()
    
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
