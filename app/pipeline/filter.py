"""Configurable filter engine (PRD section 11).

Independent of scraping. Order: location -> include -> exclude ->
employment/workplace -> diagnostic reason. New categories are
configuration-only changes.
"""
from __future__ import annotations

from pydantic import BaseModel

from app.core.config import FiltersConfig
from app.models.job import Job
from app.pipeline.normalize import clean_text


class FilterDecision(BaseModel):
    matched: bool
    reason: str | None = None  # included|no_category_match|excluded_location|excluded_keyword|excluded_employment_type|excluded_workplace_type
    keyword: str | None = None
    category: str | None = None


class FilterEngine:
    def __init__(self, config: FiltersConfig) -> None:
        self._categories: list[tuple[str, list[str], list[str], list[str], list[str]]] = []
        for name, rules in config.categories.items():
            self._categories.append((
                name,
                [k.strip().lower() for k in rules.include if k.strip()],
                [k.strip().lower() for k in rules.exclude if k.strip()],
                [k.strip().lower() for k in rules.employment_types],
                [k.strip().lower() for k in rules.workplace_types],
            ))
        self._excludes = [k.strip().lower() for k in config.exclude_title_keywords if k.strip()]
        self._countries = [c.strip().lower() for c in config.location.countries if c.strip()]

    def match_category(self, title: str) -> tuple[str | None, str | None]:
        """First category whose include keyword is a substring of the title."""
        lowered = (clean_text(title) or "").lower()
        for name, include, *_rest in self._categories:
            for keyword in include:
                if keyword in lowered:
                    return name, keyword
        return None, None

    def apply(self, job: Job) -> FilterDecision:
        title = (clean_text(job.job_title) or "").lower()

        # 2. location filter (unknown country is not an exclusion)
        if self._countries and job.country and job.country.lower() not in self._countries:
            return FilterDecision(matched=False, reason="excluded_location")

        # 3. include rules -> category
        for name, include, _exclude, employment, workplace in self._categories:
            hit = next((k for k in include if k in title), None)
            if hit is None:
                continue
            # 4. exclude rules (global + per-category)
            for keyword in self._excludes + _exclude:
                if keyword in title:
                    return FilterDecision(matched=False, reason="excluded_keyword", keyword=keyword)
            # 5. employment / workplace rules (only when the job provides the value)
            if employment and job.employment_type and job.employment_type.lower() not in employment:
                return FilterDecision(matched=False, reason="excluded_employment_type")
            if workplace and job.workplace_type and job.workplace_type.lower() not in workplace:
                return FilterDecision(matched=False, reason="excluded_workplace_type")
            return FilterDecision(matched=True, reason="included", category=name, keyword=hit)

        return FilterDecision(matched=False, reason="no_category_match")