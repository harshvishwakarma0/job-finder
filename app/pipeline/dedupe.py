"""Deduplication (PRD section 12, Stage D3): canonical URL -> source ID -> fingerprint -> conservative similarity.

Tracks tracking parameters, fragments, layered cross-source matching, and provenance retention.
"""
from __future__ import annotations

import difflib
import re
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from pydantic import BaseModel

from app.models.job import Job

_TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "fbclid", "gclid", "msclkid", "li_fat_id", "ref", "ref_src", "ref_campaign",
    "refid", "trackingid", "position", "pagenum", "trk",
    "mc_cid", "mc_eid", "_hsenc", "_hsmi",
}

_COMPANY_NOISE_RE = re.compile(r"\b(?:pte|pty|pvt|ltd|inc|corp|corporation|co|company|limited|private|singapore|sg|australia|au|india|technologies|technology|tech|solutions|systems|services|global|group)\b", re.IGNORECASE)


def canonicalize_url(url: str) -> str:
    """Strip tracking params/fragment; lower scheme+host; normalize trailing slash."""
    url = (url or "").strip()
    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    if not scheme or not netloc:
        return url
    kept = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True) if k.lower() not in _TRACKING_PARAMS]
    path = parsed.path.rstrip("/") or "/"
    clean = urlunparse((scheme, netloc, path, parsed.params, urlencode(kept), ""))
    return clean


def _clean_str(text: str | None) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().casefold())


def _norm_company(company: str | None) -> str:
    cleaned = _clean_str(company)
    cleaned = _COMPANY_NOISE_RE.sub("", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _fingerprint(job: Job) -> str:
    """Cross-source fingerprint: normalized company + title + location."""
    if job.city and job.country and job.city.casefold() != job.country.casefold():
        location = f"{job.city}, {job.country}"
    else:
        location = job.country or job.location
    return "|".join(_clean_str(part) for part in (job.company, job.job_title, location))


def _text_similarity(str1: str | None, str2: str | None, is_company: bool = False) -> float:
    if is_company:
        s1, s2 = _norm_company(str1), _norm_company(str2)
    else:
        s1, s2 = _clean_str(str1), _clean_str(str2)
    if not s1 or not s2:
        return 0.0
    if s1 == s2:
        return 1.0
    return difflib.SequenceMatcher(None, s1, s2).ratio()


def _merge_provenance(primary: Job, candidate: Job) -> None:
    """Merge source provenance, non-empty description, skills, and salary into primary record."""
    if candidate.source and candidate.source not in primary.sources:
        primary.sources.append(candidate.source)
    if candidate.url and candidate.url not in primary.source_urls:
        primary.source_urls.append(candidate.url)
    if candidate.source_job_id and candidate.source_job_id not in primary.source_job_ids:
        primary.source_job_ids.append(candidate.source_job_id)
    primary.duplicate_source_count = len(set(primary.sources))

    # Prefer richer description if primary was missing or snippet was shorter
    p_desc = primary.description_snippet or ""
    c_desc = candidate.description_snippet or ""
    if len(c_desc) > len(p_desc):
        primary.description_snippet = c_desc

    # Union skills
    if candidate.skills:
        combined = set(primary.skills) | set(candidate.skills)
        primary.skills = sorted(list(combined))

    # Merge salary if primary lacked it
    if primary.salary_min is None and candidate.salary_min is not None:
        primary.salary_min = candidate.salary_min
        primary.salary_max = candidate.salary_max
        primary.salary_currency = candidate.salary_currency
        primary.salary_text = candidate.salary_text

    # Merge employment/workplace type if primary lacked it
    if primary.workplace_type is None and candidate.workplace_type is not None:
        primary.workplace_type = candidate.workplace_type
    if primary.employment_type is None and candidate.employment_type is not None:
        primary.employment_type = candidate.employment_type


class DedupeDecision(BaseModel):
    duplicate: bool
    reason: str | None = None  # duplicate_url | duplicate_source_id | duplicate_fingerprint | duplicate_similarity
    similarity_score: float | None = None


class DuplicateDetector:
    """Multi-layer cross-source deduplication with provenance aggregation."""

    def __init__(self, *, debug: bool = False, similarity_threshold: float = 0.85) -> None:
        self._urls: dict[str, Job] = {}
        self._source_ids: dict[str, Job] = {}
        self._fingerprints: dict[str, Job] = {}
        self._primary_jobs: list[Job] = []
        self._debug = debug
        self._similarity_threshold = similarity_threshold
        self._decisions: list[tuple[str, str]] = []

    def check(self, job: Job) -> DedupeDecision:
        canonical = canonicalize_url(job.url)
        decision: DedupeDecision | None = None
        target_primary: Job | None = None

        # Level 1 — Exact canonical URL match
        if canonical in self._urls:
            target_primary = self._urls[canonical]
            decision = DedupeDecision(duplicate=True, reason="duplicate_url", similarity_score=1.0)

        # Level 2 — Same source job ID (within same source)
        elif job.source_job_id and f"{job.source}:{job.source_job_id}" in self._source_ids:
            target_primary = self._source_ids[f"{job.source}:{job.source_job_id}"]
            decision = DedupeDecision(duplicate=True, reason="duplicate_source_id", similarity_score=1.0)

        # Level 3 — Normalized content fingerprint match
        else:
            fp = _fingerprint(job)
            if fp in self._fingerprints:
                target_primary = self._fingerprints[fp]
                decision = DedupeDecision(duplicate=True, reason="duplicate_fingerprint", similarity_score=1.0)

            # Level 4 — Conservative cross-source text similarity
            if decision is None or not decision.duplicate:
                for primary in self._primary_jobs:
                    comp_sim = _text_similarity(job.company, primary.company, is_company=True)
                    title_sim = _text_similarity(job.job_title, primary.job_title)
                    loc_sim = _text_similarity(job.location, primary.location)

                    if loc_sim < 0.70:
                        continue

                    overall = (comp_sim * 0.4) + (title_sim * 0.4) + (loc_sim * 0.2)
                    if comp_sim >= 0.80 and title_sim >= 0.80 and overall >= self._similarity_threshold:
                        target_primary = primary
                        decision = DedupeDecision(duplicate=True, reason="duplicate_similarity", similarity_score=round(overall, 3))
                        break

        if decision is None:
            decision = DedupeDecision(duplicate=False)

        if decision.duplicate and target_primary is not None:
            _merge_provenance(target_primary, job)
        else:
            # Register new primary record
            self._primary_jobs.append(job)
            self._urls[canonical] = job
            if job.source_job_id:
                self._source_ids[f"{job.source}:{job.source_job_id}"] = job
            fp = _fingerprint(job)
            self._fingerprints[fp] = job

        if self._debug:
            self._decisions.append((job.job_id or job.url, decision.reason or "accepted"))
        return decision

    @property
    def decisions(self) -> list[tuple[str, str]]:
        """Debug trail of (job_id, reason) pairs in insertion order."""
        return list(self._decisions)