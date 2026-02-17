"""Digest reports endpoints: list, get, PDF download."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from ci_hub.schemas.digest import WeeklyDigest

router = APIRouter()

# In-memory store (production: persistent storage)
_digests: dict[str, WeeklyDigest] = {}


@router.get("/", response_model=list[WeeklyDigest])
async def list_reports():
    return list(_digests.values())


@router.get("/{digest_id}", response_model=WeeklyDigest)
async def get_report(digest_id: str):
    if digest_id not in _digests:
        raise HTTPException(status_code=404, detail="Digest not found")
    return _digests[digest_id]


@router.get("/{digest_id}/pdf")
async def download_pdf(digest_id: str):
    if digest_id not in _digests:
        raise HTTPException(status_code=404, detail="Digest not found")
    digest = _digests[digest_id]
    if not digest.pdf_path:
        raise HTTPException(status_code=404, detail="PDF not generated")
    return FileResponse(
        digest.pdf_path,
        media_type="application/pdf",
        filename=f"digest-{digest_id}.pdf",
    )
