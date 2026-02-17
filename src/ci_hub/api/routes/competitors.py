"""Competitor CRUD and scan trigger endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ci_hub.schemas.competitor import Competitor, MonitoringConfig

router = APIRouter()

# In-memory store (production: Redis/DB)
_competitors: dict[str, Competitor] = {}


@router.get("/", response_model=list[Competitor])
async def list_competitors():
    return list(_competitors.values())


@router.get("/{competitor_id}", response_model=Competitor)
async def get_competitor(competitor_id: str):
    if competitor_id not in _competitors:
        raise HTTPException(status_code=404, detail="Competitor not found")
    return _competitors[competitor_id]


@router.post("/", response_model=Competitor, status_code=201)
async def create_competitor(competitor: Competitor):
    if competitor.id in _competitors:
        raise HTTPException(status_code=409, detail="Competitor already exists")
    _competitors[competitor.id] = competitor
    return competitor


@router.put("/{competitor_id}", response_model=Competitor)
async def update_competitor(competitor_id: str, competitor: Competitor):
    if competitor_id not in _competitors:
        raise HTTPException(status_code=404, detail="Competitor not found")
    _competitors[competitor_id] = competitor
    return competitor


@router.delete("/{competitor_id}", status_code=204)
async def delete_competitor(competitor_id: str):
    if competitor_id not in _competitors:
        raise HTTPException(status_code=404, detail="Competitor not found")
    del _competitors[competitor_id]


@router.post("/{competitor_id}/scan", status_code=202)
async def trigger_scan(competitor_id: str):
    if competitor_id not in _competitors:
        raise HTTPException(status_code=404, detail="Competitor not found")
    # In production: publish to event bus or start Temporal workflow
    return {"status": "scan_triggered", "competitor_id": competitor_id}
