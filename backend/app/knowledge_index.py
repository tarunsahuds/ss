"""Hybrid (keyword + semantic) search over the seeded knowledge base.

Keyword side: BM25 over tokenized text.
Semantic side: OpenAI embeddings (cosine sim) when an API key is set; otherwise a
hashing-based bag-of-words vector fallback so the system still runs end to end.
Final score is a weighted sum, with the lexical signal weighted slightly higher to
favour exact-language matches typical of operational complaints.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Iterable

import numpy as np
from rank_bm25 import BM25Okapi

from .config import get_settings
from .knowledge_data import FRESHDESK_HISTORY, POLICY_DOCS


_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")


def _tokenize(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text or "")]


@dataclass
class KBDoc:
    id: str
    source: str  # "freshdesk" | "policy"
    title: str
    text: str
    payload: dict


def _build_corpus() -> list[KBDoc]:
    docs: list[KBDoc] = []
    for t in FRESHDESK_HISTORY:
        body = " ".join([t["title"], t["complaint"], t["resolution"], " ".join(t.get("tags", []))])
        docs.append(KBDoc(id=t["id"], source="freshdesk", title=t["title"], text=body, payload=t))
    for p in POLICY_DOCS:
        body = " ".join([p["title"], p["body"]])
        docs.append(KBDoc(id=p["id"], source="policy", title=p["title"], text=body, payload=p))
    return docs


def _hash_embed(text: str, dim: int = 256) -> np.ndarray:
    """Cheap deterministic embedding fallback when no OpenAI key is configured."""
    vec = np.zeros(dim, dtype=np.float32)
    for tok in _tokenize(text):
        h = (hash(tok) & 0xFFFFFFFF) % dim
        vec[h] += 1.0
    n = np.linalg.norm(vec)
    return vec / n if n > 0 else vec


class KnowledgeIndex:
    def __init__(self) -> None:
        self.docs = _build_corpus()
        tokenized = [_tokenize(d.text) for d in self.docs]
        self.bm25 = BM25Okapi(tokenized)
        self._settings = get_settings()
        self._embed_cache: dict[str, np.ndarray] = {}
        self._embeddings_disabled = False
        self._doc_embeddings: np.ndarray = self._embed_many([d.text for d in self.docs])

    # ---------------- embeddings ----------------
    def _embed_client(self):
        """(client, deployment_or_model) for embeddings, or (None, None)."""
        s = self._settings
        if s.azure_openai_api_key and s.azure_openai_endpoint:
            from openai import AzureOpenAI

            client = AzureOpenAI(
                api_key=s.azure_openai_api_key,
                api_version=s.azure_openai_api_version,
                azure_endpoint=s.azure_openai_endpoint,
            )
            return client, s.azure_openai_embed_deployment
        if s.openai_api_key:
            from openai import OpenAI

            return OpenAI(api_key=s.openai_api_key), s.openai_embed_model
        return None, None

    def _embed_many(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, 256), dtype=np.float32)
        if not self._embeddings_disabled:
            client, model = self._embed_client()
            if client is not None:
                try:
                    resp = client.embeddings.create(model=model, input=texts)
                    arr = np.array([d.embedding for d in resp.data], dtype=np.float32)
                    norms = np.linalg.norm(arr, axis=1, keepdims=True)
                    norms[norms == 0] = 1.0
                    return arr / norms
                except Exception:
                    # Embedding deployment likely missing on Azure; switch to
                    # hash fallback for the rest of this process's lifetime
                    # so we don't hammer the API with failing calls.
                    self._embeddings_disabled = True
        return np.stack([_hash_embed(t) for t in texts])

    def _embed_one(self, text: str) -> np.ndarray:
        if text in self._embed_cache:
            return self._embed_cache[text]
        emb = self._embed_many([text])[0]
        self._embed_cache[text] = emb
        return emb

    # ---------------- search ----------------
    def search(
        self,
        query: str,
        *,
        top_k: int = 4,
        sources: Iterable[str] = ("freshdesk", "policy"),
        bm25_weight: float = 0.55,
        sem_weight: float = 0.45,
    ) -> list[dict]:
        if not query.strip():
            return []
        tokens = _tokenize(query)
        bm25_scores = np.array(self.bm25.get_scores(tokens), dtype=np.float32)
        if bm25_scores.max() > 0:
            bm25_norm = bm25_scores / bm25_scores.max()
        else:
            bm25_norm = bm25_scores

        q_emb = self._embed_one(query)
        sem_scores = self._doc_embeddings @ q_emb  # already normalized
        sem_norm = (sem_scores + 1.0) / 2.0  # to [0,1]

        combined = bm25_weight * bm25_norm + sem_weight * sem_norm

        results: list[tuple[float, KBDoc, float, float]] = []
        for i, doc in enumerate(self.docs):
            if doc.source not in sources:
                continue
            results.append((float(combined[i]), doc, float(bm25_norm[i]), float(sem_norm[i])))

        results.sort(key=lambda r: r[0], reverse=True)
        out = []
        for score, doc, bm, sem in results[:top_k]:
            out.append(
                {
                    "id": doc.id,
                    "source": doc.source,
                    "title": doc.title,
                    "score": round(score, 4),
                    "bm25": round(bm, 4),
                    "semantic": round(sem, 4),
                    "payload": doc.payload,
                }
            )
        return out

    def search_with_fallback(self, query: str, top_k: int = 3) -> dict:
        """Primary: Freshdesk history. Fallback: policy docs if top match is weak."""
        primary = self.search(query, top_k=top_k, sources=("freshdesk",))
        used_fallback = False
        fallback: list[dict] = []
        top_score = primary[0]["score"] if primary else 0.0
        if top_score < 0.45:
            fallback = self.search(query, top_k=top_k, sources=("policy",))
            used_fallback = True
        return {
            "primary": primary,
            "fallback": fallback,
            "used_fallback": used_fallback,
            "top_score": round(top_score, 4),
        }


# module-level singleton built lazily
_index: KnowledgeIndex | None = None


def get_index() -> KnowledgeIndex:
    global _index
    if _index is None:
        _index = KnowledgeIndex()
    return _index
