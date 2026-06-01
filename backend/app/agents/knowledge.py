"""Agent 6: Knowledge Agent.

Hybrid (BM25 + embedding) retrieval over Freshdesk history first; policy docs as
fallback when no strong historical match. The orchestrator stores the surfaced
sources on the ticket and feeds them to the Resolution Drafting Agent.
"""
from __future__ import annotations

from ..knowledge_index import get_index
from .base import PipelineContext


def run(ctx: PipelineContext) -> dict:
    if ctx.stopped:
        return {"skipped": True}
    query_parts = [ctx.working_text or ctx.original_text]
    if ctx.category:
        query_parts.append(ctx.category)
    query = "\n".join(query_parts)

    result = get_index().search_with_fallback(query, top_k=3)
    ctx.knowledge = result

    def _trim(items: list[dict]) -> list[dict]:
        out = []
        for r in items:
            out.append(
                {
                    "id": r["id"],
                    "source": r["source"],
                    "title": r["title"],
                    "score": r["score"],
                    "bm25": r["bm25"],
                    "semantic": r["semantic"],
                }
            )
        return out

    return {
        "query": query[:300],
        "primary": _trim(result["primary"]),
        "fallback": _trim(result["fallback"]),
        "used_fallback": result["used_fallback"],
        "top_score": result["top_score"],
    }
