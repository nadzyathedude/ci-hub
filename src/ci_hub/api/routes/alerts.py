"""Alert history and stats endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from ci_hub.schemas.events import Alert

router = APIRouter()

# In-memory store (production: persistent storage)
_alerts: list[Alert] = []


@router.get("/", response_model=list[Alert])
async def list_alerts(
    severity: str | None = None,
    competitor_id: str | None = None,
    limit: int = 50,
):
    filtered = _alerts
    if severity:
        filtered = [a for a in filtered if a.severity == severity]
    if competitor_id:
        filtered = [a for a in filtered if a.competitor_id == competitor_id]
    return filtered[:limit]


@router.get("/stats")
async def alert_stats():
    severity_counts: dict[str, int] = {}
    competitor_counts: dict[str, int] = {}
    for alert in _alerts:
        severity_counts[alert.severity] = severity_counts.get(alert.severity, 0) + 1
        competitor_counts[alert.competitor_id] = competitor_counts.get(alert.competitor_id, 0) + 1
    return {
        "total": len(_alerts),
        "by_severity": severity_counts,
        "by_competitor": competitor_counts,
    }
