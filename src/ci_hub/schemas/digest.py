"""Weekly digest report schemas."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class SectionType(StrEnum):
    EXECUTIVE_SUMMARY = "executive_summary"
    PRICING = "pricing"
    PRODUCT = "product"
    NEWS = "news"
    TRENDS = "trends"


class DigestSection(BaseModel):
    """A single section of the weekly digest."""

    section_type: SectionType
    title: str
    content_markdown: str
    charts: list[str] = Field(
        default_factory=list,
        description="File paths or base64-encoded chart images",
    )
    order: int = 0


class WeeklyDigest(BaseModel):
    """Complete weekly competitive intelligence digest."""

    id: str = ""
    period_start: datetime
    period_end: datetime
    competitors: list[str] = Field(default_factory=list)
    sections: list[DigestSection] = Field(default_factory=list)
    full_markdown: str = ""
    pdf_path: str | None = None
    generated_at: datetime = Field(default_factory=datetime.utcnow)
