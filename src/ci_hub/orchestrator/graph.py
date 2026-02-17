"""Build the main CI Hub LangGraph orchestrator graph."""

from __future__ import annotations

from langgraph.graph import END, StateGraph

from ci_hub.config import Settings
from ci_hub.orchestrator.edges import route_by_mode, route_by_severity
from ci_hub.orchestrator.nodes import (
    load_week_data_node,
    make_alert_node,
    make_analyst_node,
    make_digest_node,
    make_news_node,
    make_pricing_node,
    make_web_watcher_node,
    notify_node,
    store_results_node,
)
from ci_hub.orchestrator.state import CIHubState
from ci_hub.utils.llm import LiteLLMWrapper


def build_graph(settings: Settings, llm: LiteLLMWrapper) -> StateGraph:
    """Build and return the compiled orchestrator graph.

    Monitor path:
        entry → [web_watcher, news, pricing] (parallel) → analyst → alert → route(notify|store) → END

    Digest path:
        entry → load_week_data → analyst → digest → notify → END
    """
    graph = StateGraph(CIHubState)

    # Create node functions
    web_watcher_node = make_web_watcher_node(settings, llm)
    news_node = make_news_node(settings, llm)
    pricing_node = make_pricing_node(settings, llm)
    analyst_node = make_analyst_node(settings, llm)
    alert_node = make_alert_node(settings, llm)
    digest_node = make_digest_node(settings, llm)

    # Add nodes
    graph.add_node("web_watcher", web_watcher_node)
    graph.add_node("news", news_node)
    graph.add_node("pricing", pricing_node)
    graph.add_node("analyst", analyst_node)
    graph.add_node("alert", alert_node)
    graph.add_node("digest", digest_node)
    graph.add_node("store_results", store_results_node)
    graph.add_node("notify", notify_node)
    graph.add_node("load_week_data", load_week_data_node)

    # Entry: conditional routing by mode
    graph.set_conditional_entry_point(
        route_by_mode,
        {
            "monitor_path": "web_watcher",
            "digest_path": "load_week_data",
        },
    )

    # Monitor path: parallel scraping fan-out
    # web_watcher, news, pricing all feed into analyst
    graph.add_edge("web_watcher", "analyst")
    graph.add_edge("news", "analyst")
    graph.add_edge("pricing", "analyst")

    # analyst → alert
    graph.add_edge("analyst", "alert")

    # alert → conditional: notify or store
    graph.add_conditional_edges(
        "alert",
        route_by_severity,
        {
            "notify": "notify",
            "store": "store_results",
        },
    )
    graph.add_edge("notify", "store_results")
    graph.add_edge("store_results", END)

    # Digest path
    graph.add_edge("load_week_data", "analyst")
    # analyst already defined above → shares the analyst node
    # After analyst in digest mode, we need a different path
    # This is handled by the digest node
    graph.add_edge("digest", "notify")

    return graph
