"""Integration test for RAG pipeline — requires Qdrant running."""

from __future__ import annotations

import pytest
from qdrant_client import AsyncQdrantClient

from ci_hub.config import QdrantSettings
from ci_hub.rag.knowledge_base import KnowledgeBase

pytestmark = pytest.mark.skipif(
    True,  # Set to False when Qdrant is running
    reason="Requires Qdrant container",
)


@pytest.fixture
async def kb():
    settings = QdrantSettings(collection="ci_hub_test")
    client = AsyncQdrantClient(url="http://localhost:6333")
    kb = KnowledgeBase(settings, client=client)
    await kb.initialize()
    yield kb
    # Cleanup
    await client.delete_collection("ci_hub_test")


class TestRAGPipeline:
    async def test_index_and_search(self, kb):
        count = await kb.store_agent_results(
            "Acme Corp released a new AI-powered analytics product at $99/month",
            competitor_id="acme",
            agent="web_watcher",
        )
        assert count > 0

        results = await kb.query("analytics product pricing", competitor_id="acme")
        assert len(results) > 0
        assert results[0].competitor_id == "acme"

    async def test_context_for_agent(self, kb):
        await kb.store_agent_results(
            "Globex increased prices by 20% across all tiers",
            competitor_id="globex",
            agent="pricing",
        )
        await kb.store_agent_results(
            "Acme launched premium enterprise plan",
            competitor_id="acme",
            agent="pricing",
        )

        chunks = await kb.get_context_for_agent(
            "pricing changes",
            competitor_ids=["acme", "globex"],
            limit=5,
        )
        assert len(chunks) > 0
