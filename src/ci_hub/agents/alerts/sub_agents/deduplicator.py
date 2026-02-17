"""DeduplicatorSubAgent -- embedding-based near-duplicate detection for alerts."""

from __future__ import annotations

import hashlib
from typing import Any

import numpy as np
from litellm import aembedding

from ci_hub.agents.base import BaseSubAgent
from ci_hub.config import Settings
from ci_hub.schemas.events import Alert
from ci_hub.utils.llm import LiteLLMWrapper
from ci_hub.utils.logging import get_logger

log = get_logger(__name__)

_SIMILARITY_THRESHOLD = 0.92  # cosine similarity above which two alerts are near-dupes


def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    dot = float(np.dot(a, b))
    norm = float(np.linalg.norm(a) * np.linalg.norm(b))
    if norm == 0.0:
        return 0.0
    return dot / norm


class DeduplicatorSubAgent(BaseSubAgent):
    """Remove near-duplicate alerts using embedding cosine similarity."""

    name: str = "deduplicator"
    parent_agent: str = "alert_agent"

    def __init__(self, settings: Settings, llm: LiteLLMWrapper) -> None:
        super().__init__(settings, llm)
        self._embedding_model = settings.qdrant.embedding_model
        self._api_key = settings.llm.api_key
        self._threshold = _SIMILARITY_THRESHOLD

    # ------------------------------------------------------------------
    # Embedding helpers
    # ------------------------------------------------------------------

    def _alert_text(self, alert: Alert) -> str:
        return f"[{alert.competitor_id}] {alert.title}: {alert.body}"

    def _content_hash(self, text: str) -> str:
        return hashlib.sha256(text.encode()).hexdigest()

    async def _embed_texts(self, texts: list[str]) -> list[np.ndarray]:
        """Batch-embed a list of texts via LiteLLM."""
        response = await aembedding(
            model=self._embedding_model,
            input=texts,
            api_key=self._api_key,
        )
        return [np.array(item["embedding"], dtype=np.float32) for item in response.data]

    # ------------------------------------------------------------------
    # Core execute -- operates on the full alert list, not a single item
    # ------------------------------------------------------------------

    async def execute(self, input_data: Any) -> list[Alert]:
        """Deduplicate a list of ``Alert`` objects.

        *input_data* must be ``list[Alert]``.  Returns the deduplicated list,
        keeping the first occurrence (highest-index alerts are dropped as dupes).
        """
        alerts: list[Alert] = input_data
        if len(alerts) <= 1:
            return alerts

        # Fast exact-duplicate pass (same title + competitor_id)
        seen_hashes: set[str] = set()
        unique_alerts: list[Alert] = []
        for alert in alerts:
            h = self._content_hash(self._alert_text(alert))
            if h not in seen_hashes:
                seen_hashes.add(h)
                unique_alerts.append(alert)

        if len(unique_alerts) <= 1:
            log.info("dedup_exact_pass", kept=len(unique_alerts), dropped=len(alerts) - len(unique_alerts))
            return unique_alerts

        # Semantic near-duplicate pass
        texts = [self._alert_text(a) for a in unique_alerts]
        try:
            embeddings = await self._embed_texts(texts)
        except Exception as exc:
            log.warning("embedding_failed_skipping_semantic_dedup", error=str(exc))
            return unique_alerts

        keep_mask = [True] * len(unique_alerts)
        for i in range(len(embeddings)):
            if not keep_mask[i]:
                continue
            for j in range(i + 1, len(embeddings)):
                if not keep_mask[j]:
                    continue
                sim = _cosine_similarity(embeddings[i], embeddings[j])
                if sim >= self._threshold:
                    keep_mask[j] = False
                    log.debug(
                        "near_duplicate_dropped",
                        kept=unique_alerts[i].title,
                        dropped=unique_alerts[j].title,
                        similarity=round(sim, 4),
                    )

        result = [a for a, keep in zip(unique_alerts, keep_mask) if keep]
        dropped = len(alerts) - len(result)
        if dropped:
            log.info("dedup_complete", original=len(alerts), kept=len(result), dropped=dropped)
        return result
