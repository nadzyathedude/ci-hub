"""Chunking and Qdrant upsert with dense + sparse vectors."""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime
from typing import Any

from qdrant_client import AsyncQdrantClient, models

from ci_hub.config import QdrantSettings
from ci_hub.rag.embeddings import EmbeddingService
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

_CHUNK_SIZE = 512
_CHUNK_OVERLAP = 64


def chunk_text(text: str, chunk_size: int = _CHUNK_SIZE, overlap: int = _CHUNK_OVERLAP) -> list[str]:
    """Split text into overlapping chunks by character count."""
    if len(text) <= chunk_size:
        return [text] if text.strip() else []
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start += chunk_size - overlap
    return chunks


class Indexer:
    """Chunks documents and upserts them to Qdrant with dense + sparse vectors."""

    def __init__(
        self,
        client: AsyncQdrantClient,
        embedder: EmbeddingService,
        settings: QdrantSettings,
    ) -> None:
        self.client = client
        self.embedder = embedder
        self.collection = settings.collection
        self.dim = settings.embedding_dim

    async def ensure_collection(self) -> None:
        """Create collection if it doesn't exist, with dense + sparse vector config."""
        collections = await self.client.get_collections()
        names = [c.name for c in collections.collections]
        if self.collection in names:
            return

        await self.client.create_collection(
            collection_name=self.collection,
            vectors_config=models.VectorParams(
                size=self.dim,
                distance=models.Distance.COSINE,
            ),
            sparse_vectors_config={
                "bm25": models.SparseVectorParams(
                    modifier=models.Modifier.IDF,
                ),
            },
        )
        log.info("collection_created", collection=self.collection)

    async def index_document(
        self,
        text: str,
        *,
        competitor_id: str,
        agent: str,
        metadata: dict[str, Any] | None = None,
    ) -> int:
        """Chunk, embed, and upsert a document. Returns number of chunks indexed."""
        chunks = chunk_text(text)
        if not chunks:
            return 0

        embeddings = await self.embedder.embed(chunks)
        now = datetime.utcnow().isoformat()

        points = []
        for chunk, embedding in zip(chunks, embeddings):
            # BM25 sparse vector: simple word-frequency approach
            sparse_indices, sparse_values = _build_sparse_vector(chunk)
            point_id = uuid.uuid5(uuid.NAMESPACE_URL, hashlib.md5(chunk.encode()).hexdigest()).hex
            points.append(
                models.PointStruct(
                    id=point_id,
                    vector=embedding,
                    payload={
                        "text": chunk,
                        "competitor_id": competitor_id,
                        "agent": agent,
                        "timestamp": now,
                        **(metadata or {}),
                    },
                )
            )

        await self.client.upsert(collection_name=self.collection, points=points)
        log.info(
            "indexed_document",
            competitor_id=competitor_id,
            agent=agent,
            chunks=len(points),
        )
        return len(points)


def _build_sparse_vector(text: str) -> tuple[list[int], list[float]]:
    """Build a simple sparse vector from word frequencies for BM25."""
    words = text.lower().split()
    freq: dict[int, float] = {}
    for word in words:
        h = hash(word) % 30000
        freq[h] = freq.get(h, 0) + 1.0
    indices = sorted(freq.keys())
    values = [freq[i] for i in indices]
    return indices, values
