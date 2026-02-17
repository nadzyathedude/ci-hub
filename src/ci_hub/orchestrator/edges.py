"""Conditional edge functions for the orchestrator graph."""

from __future__ import annotations

from ci_hub.orchestrator.state import RunMode


def route_by_mode(state: dict) -> str:
    """Route to monitor or digest path based on mode."""
    mode = state.get("mode", RunMode.MONITOR)
    if mode == RunMode.DIGEST:
        return "digest_path"
    return "monitor_path"


def route_by_severity(state: dict) -> str:
    """After analysis, decide whether to generate alerts."""
    alerts = state.get("alerts", [])
    has_critical = any(
        a.get("severity") in ("critical", "high") for a in alerts
    )
    if has_critical:
        return "notify"
    return "store"
