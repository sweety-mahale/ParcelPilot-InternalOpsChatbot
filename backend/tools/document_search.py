"""
Tool 1: search_documents
RAG over pgvector — ops agents can search across all documents.
Results ranked by reliability (most authoritative first).
Deprecated and historical sources are flagged explicitly.
"""
from typing import Optional
from langchain_core.tools import tool
import asyncpg
from core.vector_store import similarity_search


def make_document_search_tool(conn: asyncpg.Connection, user_role: str):
    @tool
    async def search_documents(
        query: str,
        source_types: Optional[str] = None,
        account_scope: Optional[str] = None,
    ) -> dict:
        """
        Search ParcelPilot's policy documents, SOPs, customer agreements,
        and product guides using semantic similarity.

        Use this tool when you need to look up:
        - Support policies (SLAs, severity definitions)
        - Cancellation rules or service credit policies
        - Customer-specific agreement terms (Northstar, LumenWorks)
        - Product feature availability or known issues
        - Any document-based information

        Args:
            query: Natural language question or topic to search for
            source_types: Optional comma-separated filter.
                Values: policy, sop, agreement, guide, deprecated
            account_scope: Optional account ID to include account-specific docs
                (e.g. "ACCT-001"). Leave None to search all docs.

        Returns:
            Ranked list of matching document chunks with reliability metadata.
            IMPORTANT: Check reliability_label and is_deprecated flags.
            Never apply a deprecated source if a current one exists.
        """
        from auth.permissions import has_permission
        if not has_permission(user_role, "search_documents"):
            return {
                "status": "error",
                "error": "Access Denied: You are not authorized to access this resource."
            }

        types_list = None
        if source_types:
            types_list = [t.strip() for t in source_types.split(",")]

        chunks = await similarity_search(
            conn=conn,
            query=query,
            top_k=6,
            account_scope=account_scope,
            source_types=types_list,
        )

        if not chunks:
            return {
                "found": False,
                "message": "No relevant documents found for this query.",
                "chunks": [],
            }

        # Group by reliability for clearer agent reasoning
        current = [c for c in chunks if not c["is_deprecated"] and not c["is_historical"]]
        deprecated = [c for c in chunks if c["is_deprecated"]]
        historical = [c for c in chunks if c["is_historical"]]

        return {
            "found": True,
            "total_chunks": len(chunks),
            "authoritative_chunks": len(current),
            "chunks": chunks,
            "warnings": [
                f"⚠️ {len(deprecated)} deprecated source(s) returned — do NOT use for current guidance"
                if deprecated else None,
                f"⚠️ {len(historical)} historical ticket resolution(s) — treat as context only, may be incorrect"
                if historical else None,
            ],
            "instruction": (
                "Use chunks in order of reliability_rank (lower = more trusted). "
                "A signed customer agreement (rank 1) overrides all other sources for that account."
            ),
        }

    return search_documents
