"""Knowledge base facade: high-level API for store + query operations."""

from __future__ import annotations

from typing import Any

from qdrant_client import AsyncQdrantClient

from ci_hub.config import QdrantSettings
from ci_hub.rag.embeddings import EmbeddingService
from ci_hub.rag.indexer import Indexer
from ci_hub.rag.retriever import HybridRetriever
from ci_hub.schemas.analysis import RAGChunk
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)


class KnowledgeBase:
    """Facade for RAG operations: indexing agent results and querying context."""

    def __init__(self, settings: QdrantSettings, client: AsyncQdrantClient | None = None) -> None:
        self._client = client or AsyncQdrantClient(url=settings.url)
        self._embedder = EmbeddingService(settings)
        self._indexer = Indexer(self._client, self._embedder, settings)
        self._retriever = HybridRetriever(self._client, self._embedder, settings)
        self._settings = settings

    async def initialize(self) -> None:
        """Ensure the collection exists."""
        await self._indexer.ensure_collection()

    async def store_agent_results(
        self,
        text: str,
        *,
        competitor_id: str,
        agent: str,
        metadata: dict[str, Any] | None = None,
    ) -> int:
        """Index agent output into the knowledge base. Returns chunk count."""
        return await self._indexer.index_document(
            text,
            competitor_id=competitor_id,
            agent=agent,
            metadata=metadata,
        )

    async def query(
        self,
        text: str,
        *,
        competitor_id: str | None = None,
        agent: str | None = None,
        limit: int = 10,
    ) -> list[RAGChunk]:
        """Hybrid search the knowledge base."""
        return await self._retriever.query(
            text,
            competitor_id=competitor_id,
            agent=agent,
            limit=limit,
        )

    async def get_context_for_agent(
        self,
        query: str,
        *,
        competitor_ids: list[str] | None = None,
        limit: int = 10,
    ) -> list[RAGChunk]:
        """Retrieve relevant context for an agent, optionally scoped to competitors."""
        if not competitor_ids:
            return await self.query(query, limit=limit)

        all_chunks: list[RAGChunk] = []
        for cid in competitor_ids:
            chunks = await self.query(query, competitor_id=cid, limit=limit)
            all_chunks.extend(chunks)

        all_chunks.sort(key=lambda c: c.score, reverse=True)
        return all_chunks[:limit]
