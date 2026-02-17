"""Temporal activity definitions — the actual work executed by workflows."""

from __future__ import annotations

from temporalio import activity

from ci_hub.utils.logging import get_logger

log = get_logger(__name__)


@activity.defn
async def run_monitoring_cycle(competitor_ids: list[str]) -> dict:
    """Execute a single monitoring cycle for the given competitors.

    Invokes the LangGraph orchestrator in 'monitor' mode.
    """
    log.info("activity_monitoring_start", competitors=competitor_ids)

    # Lazy import to avoid circular deps at module level
    from ci_hub.config import get_settings
    from ci_hub.orchestrator.state import RunMode
    from ci_hub.utils.llm import LiteLLMWrapper

    settings = get_settings()
    llm = LiteLLMWrapper(settings.llm)

    from ci_hub.orchestrator.graph import build_graph

    graph = build_graph(settings, llm)
    compiled = graph.compile()

    initial_state = {
        "mode": RunMode.MONITOR,
        "competitors": [{"id": cid} for cid in competitor_ids],
        "web_changes": [],
        "news_items": [],
        "price_changes": [],
        "alerts": [],
        "errors": [],
    }
    result = await compiled.ainvoke(initial_state)
    log.info("activity_monitoring_done", alerts=len(result.get("alerts", [])))
    return result


@activity.defn
async def index_results_to_rag(results: dict) -> int:
    """Index monitoring results into the RAG knowledge base."""
    log.info("activity_index_start")

    from ci_hub.config import get_settings
    from ci_hub.rag.knowledge_base import KnowledgeBase

    settings = get_settings()
    kb = KnowledgeBase(settings.qdrant)
    await kb.initialize()

    total_chunks = 0
    for change in results.get("web_changes", []):
        if isinstance(change, dict) and change.get("summary"):
            count = await kb.store_agent_results(
                change["summary"],
                competitor_id=change.get("competitor_id", "unknown"),
                agent="web_watcher",
            )
            total_chunks += count

    for item in results.get("news_items", []):
        if isinstance(item, dict) and item.get("summary"):
            count = await kb.store_agent_results(
                item["summary"],
                competitor_id=item.get("competitor_id", "unknown"),
                agent="news",
            )
            total_chunks += count

    log.info("activity_index_done", chunks=total_chunks)
    return total_chunks


@activity.defn
async def generate_digest(competitor_ids: list[str]) -> dict:
    """Generate a weekly digest report."""
    log.info("activity_digest_start", competitors=competitor_ids)

    from ci_hub.config import get_settings
    from ci_hub.orchestrator.state import RunMode
    from ci_hub.utils.llm import LiteLLMWrapper

    settings = get_settings()
    llm = LiteLLMWrapper(settings.llm)

    from ci_hub.orchestrator.graph import build_graph

    graph = build_graph(settings, llm)
    compiled = graph.compile()

    initial_state = {
        "mode": RunMode.DIGEST,
        "competitors": [{"id": cid} for cid in competitor_ids],
        "errors": [],
    }
    result = await compiled.ainvoke(initial_state)
    log.info("activity_digest_done")
    return result
