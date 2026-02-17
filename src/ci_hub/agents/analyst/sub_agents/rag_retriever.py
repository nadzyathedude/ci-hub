"""RAGRetrieverSubAgent -- queries Qdrant hybrid search for relevant chunks."""

from __future__ import annotations

from typing import Any

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchAny

from ci_hub.agents.base import BaseSubAgent
from ci_hub.config import Settings
from ci_hub.rag.embeddings import EmbeddingService
from ci_hub.schemas.analysis import AnalystSubState, RAGChunk
from ci_hub.utils.llm import LiteLLMWrapper
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

_TOP_K = 20


class RAGRetrieverSubAgent(BaseSubAgent):
    """Retrieves relevant chunks from Qdrant via hybrid (dense + keyword) search."""

    name: str = "rag_retriever"
    parent_agent: str = "analyst"

    def __init__(self, settings: Settings, llm: LiteLLMWrapper) -> None:
        super().__init__(settings, llm)
        self._qdrant = AsyncQdrantClient(url=settings.qdrant.url)
        self._collection = settings.qdrant.collection
        self._embedder = EmbeddingService(settings.qdrant)

    async def execute(self, input_data: Any) -> dict:
        """Retrieve RAG chunks for the analyst subgraph.

        *input_data* is an ``AnalystSubState`` dict.
        Returns a partial state update with ``rag_chunks``.
        """
        state: AnalystSubState = input_data
        query = state.get("query", "")
        competitor_ids = state.get("competitor_ids", [])

        if not query:
            return {"rag_chunks": [], "errors": state.get("errors", []) + ["empty query"]}

        query_vector = await self._embedder.embed_single(query)

        search_filter: Filter | None = None
        if competitor_ids:
            search_filter = Filter(
                must=[
                    FieldCondition(
                        key="competitor_id",
                        match=MatchAny(any=competitor_ids),
                    )
                ]
            )

        results = await self._qdrant.search(
            collection_name=self._collection,
            query_vector=query_vector,
            query_filter=search_filter,
            limit=_TOP_K,
            with_payload=True,
        )

        chunks: list[dict] = []
        for hit in results:
            payload = hit.payload or {}
            chunk = RAGChunk(
                id=str(hit.id),
                text=payload.get("text", ""),
                competitor_id=payload.get("competitor_id", ""),
                agent=payload.get("agent", "unknown"),
                score=hit.score,
                metadata=payload.get("metadata", {}),
            )
            chunks.append(chunk.model_dump(mode="json"))

        log.info("rag_retrieve_done", query=query[:80], num_chunks=len(chunks))
        return {"rag_chunks": chunks}
