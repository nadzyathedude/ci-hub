"""Hybrid retriever: dense vector + BM25 sparse with RRF fusion."""

from __future__ import annotations

from qdrant_client import AsyncQdrantClient, models

from ci_hub.config import QdrantSettings
from ci_hub.rag.embeddings import EmbeddingService
from ci_hub.rag.indexer import _build_sparse_vector
from ci_hub.schemas.analysis import RAGChunk
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

_DEFAULT_LIMIT = 10
_RRF_K = 60


def rrf_fuse(
    dense_results: list[tuple[str, float, dict]],
    sparse_results: list[tuple[str, float, dict]],
    k: int = _RRF_K,
    limit: int = _DEFAULT_LIMIT,
) -> list[tuple[str, float, dict]]:
    """Reciprocal Rank Fusion of two ranked result lists.

    Each result is (id, score, payload). Returns fused list sorted by RRF score.
    """
    scores: dict[str, float] = {}
    payloads: dict[str, dict] = {}

    for rank, (doc_id, _score, payload) in enumerate(dense_results):
        scores[doc_id] = scores.get(doc_id, 0) + 1.0 / (k + rank + 1)
        payloads[doc_id] = payload

    for rank, (doc_id, _score, payload) in enumerate(sparse_results):
        scores[doc_id] = scores.get(doc_id, 0) + 1.0 / (k + rank + 1)
        payloads.setdefault(doc_id, payload)

    sorted_ids = sorted(scores, key=lambda x: scores[x], reverse=True)[:limit]
    return [(doc_id, scores[doc_id], payloads[doc_id]) for doc_id in sorted_ids]


class HybridRetriever:
    """Queries Qdrant with both dense and sparse vectors, fuses with RRF."""

    def __init__(
        self,
        client: AsyncQdrantClient,
        embedder: EmbeddingService,
        settings: QdrantSettings,
    ) -> None:
        self.client = client
        self.embedder = embedder
        self.collection = settings.collection

    async def query(
        self,
        text: str,
        *,
        competitor_id: str | None = None,
        agent: str | None = None,
        limit: int = _DEFAULT_LIMIT,
    ) -> list[RAGChunk]:
        """Hybrid search: dense + BM25 sparse with RRF fusion."""
        query_embedding = await self.embedder.embed_single(text)

        # Build filter
        conditions = []
        if competitor_id:
            conditions.append(
                models.FieldCondition(
                    key="competitor_id",
                    match=models.MatchValue(value=competitor_id),
                )
            )
        if agent:
            conditions.append(
                models.FieldCondition(
                    key="agent",
                    match=models.MatchValue(value=agent),
                )
            )
        query_filter = models.Filter(must=conditions) if conditions else None

        # Dense search
        dense_hits = await self.client.query_points(
            collection_name=self.collection,
            query=query_embedding,
            query_filter=query_filter,
            limit=limit * 2,
        )
        dense_results = [
            (str(h.id), h.score, h.payload or {}) for h in dense_hits.points
        ]

        # Sparse search
        sparse_indices, sparse_values = _build_sparse_vector(text)
        sparse_hits = await self.client.query_points(
            collection_name=self.collection,
            query=models.SparseVector(indices=sparse_indices, values=sparse_values),
            using="bm25",
            query_filter=query_filter,
            limit=limit * 2,
        )
        sparse_results = [
            (str(h.id), h.score, h.payload or {}) for h in sparse_hits.points
        ]

        # RRF fusion
        fused = rrf_fuse(dense_results, sparse_results, limit=limit)

        chunks = []
        for doc_id, score, payload in fused:
            chunks.append(
                RAGChunk(
                    id=doc_id,
                    text=payload.get("text", ""),
                    competitor_id=payload.get("competitor_id", ""),
                    agent=payload.get("agent", ""),
                    score=score,
                    metadata={
                        k: v
                        for k, v in payload.items()
                        if k not in ("text", "competitor_id", "agent", "timestamp")
                    },
                )
            )
        return chunks
