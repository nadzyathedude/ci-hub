"""OpenAI embeddings via LiteLLM with batch support and retry."""

from __future__ import annotations

from litellm import aembedding
from tenacity import retry, stop_after_attempt, wait_exponential

from ci_hub.config import QdrantSettings
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

_BATCH_SIZE = 64


class EmbeddingService:
    """Generates embeddings using the configured model."""

    def __init__(self, settings: QdrantSettings) -> None:
        self.model = settings.embedding_model
        self.dim = settings.embedding_dim

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        reraise=True,
    )
    async def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed a list of texts, batching if needed."""
        if not texts:
            return []

        all_embeddings: list[list[float]] = []
        for i in range(0, len(texts), _BATCH_SIZE):
            batch = texts[i : i + _BATCH_SIZE]
            response = await aembedding(model=self.model, input=batch)
            all_embeddings.extend([item["embedding"] for item in response.data])

        return all_embeddings

    async def embed_single(self, text: str) -> list[float]:
        """Embed a single text."""
        results = await self.embed([text])
        return results[0]
