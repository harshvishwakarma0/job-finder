"""Canonical job schema (PRD section 8).

Null is real: unavailable values are null, never fabricated.
"""
from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class Job(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: str | None = None
    source: str
    source_job_id: str | None = None
    job_title: str
    company: str
    location: str
    description_snippet: str | None = None
    post_date: date | None = None
    url: str
    category: str | None = None
    employment_type: str | None = None
    workplace_type: str | None = None
    # Canonical remote eligibility scope (Stage D4C):
    # US_ONLY | US_AND_CANADA | NORTH_AMERICA | WORLDWIDE | MULTI_COUNTRY | UNKNOWN
    remote_scope: str | None = None
    salary_min: int | None = None
    salary_max: int | None = None
    salary_currency: str | None = None
    salary_text: str | None = None
    skills: list[str] = Field(default_factory=list)
    country: str | None = None
    city: str | None = None
    state: str | None = None
    scraped_at: datetime | None = None
    canonical_url: str | None = None
    raw_post_date: str | None = None
    data_quality_score: float | None = None
    execution_mode: str = "live"  # live | fixture
    sources: list[str] = Field(default_factory=list)
    source_urls: list[str] = Field(default_factory=list)
    source_job_ids: list[str] = Field(default_factory=list)
    duplicate_source_count: int = 1

    def model_post_init(self, __context: Any) -> None:
        if not self.sources and self.source:
            self.sources = [self.source]
        if not self.source_urls and self.url:
            self.source_urls = [self.url]
        if not self.source_job_ids and self.source_job_id:
            self.source_job_ids = [self.source_job_id]
        if self.sources:
            self.duplicate_source_count = len(set(self.sources))