"""Data quality validation (PRD section 13).

Duplicate-URL detection lives in the dedupe stage; here we also count it
against the final set so the run summary can report it (PRD 22).
"""
from __future__ import annotations

from urllib.parse import urlparse

from pydantic import BaseModel, Field

from app.models.job import Job
from app.pipeline.dedupe import canonicalize_url
from app.pipeline.normalize import clean_text

_MAX_LENGTHS = {"job_title": 300, "company": 200, "location": 200, "url": 2048, "description_snippet": 100_000}
_PLACEHOLDER_PATTERNS = (
    "page not found", "no longer available", "job removed", "job expired",
    "to view this job", "lorem ipsum", "placeholder", "we couldn't find",
)
_SCORE_DROP_PER_ISSUE = 0.1


class ValidationIssue(BaseModel):
    job_id: str
    field: str
    code: str  # missing|invalid_url|too_long|placeholder|malformed_unicode
    message: str


class ValidationReport(BaseModel):
    checked: int = 0
    valid: int = 0
    dates_valid: int = 0
    duplicate_urls: int = 0
    issues: list[ValidationIssue] = Field(default_factory=list)
    counters: dict[str, int] = Field(default_factory=dict)

    def add(self, job_id: str, field: str, code: str, message: str) -> None:
        self.issues.append(ValidationIssue(job_id=job_id, field=field, code=code, message=message))
        self.counters[code] = self.counters.get(code, 0) + 1


def _valid_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc) and "." in parsed.netloc


def _is_placeholder_text(text: str) -> bool:
    lowered = text.lower()
    return any(pattern in lowered for pattern in _PLACEHOLDER_PATTERNS)


def _is_malformed_unicode(text: str) -> bool:
    try:
        text.encode("utf-8")
        return False
    except UnicodeEncodeError:
        return True


def validate_job(job: Job) -> list[ValidationIssue]:
    """Per-record checks. Optional fields missing is fine; null is real data."""
    issues: list[ValidationIssue] = []
    required = {
        "job_title": clean_text(job.job_title),
        "location": clean_text(job.location),
    }
    optional = {
        "company": clean_text(job.company) if job.company and job.company != "Not Specified" else None,
        "description_snippet": job.description_snippet,
    }
    check_fields = {**required, **optional}

    for field, value in check_fields.items():
        if value is None:
            if field in required:
                issues.append(ValidationIssue(job_id=job.job_id or "", field=field, code="missing", message=f"{field} is empty"))
            continue
        if len(value) > _MAX_LENGTHS.get(field, 10_000):
            issues.append(ValidationIssue(job_id=job.job_id or "", field=field, code="too_long", message=f"{field} exceeds {_MAX_LENGTHS[field]} chars"))
        if field in {"job_title", "description_snippet"} and _is_placeholder_text(value):
            issues.append(ValidationIssue(job_id=job.job_id or "", field=field, code="placeholder", message="title/description contains placeholder or error text"))
        if _is_malformed_unicode(value):
            issues.append(ValidationIssue(job_id=job.job_id or "", field=field, code="malformed_unicode", message=f"{field} contains invalid unicode"))

    url = clean_text(job.url)
    if not url:
        issues.append(ValidationIssue(job_id=job.job_id or "", field="url", code="missing", message="url is empty"))
    elif not _valid_url(url):
        issues.append(ValidationIssue(job_id=job.job_id or "", field="url", code="invalid_url", message=f"url is not a valid http(s) URL: {url[:120]!r}"))
    elif len(url) > _MAX_LENGTHS["url"]:
        issues.append(ValidationIssue(job_id=job.job_id or "", field="url", code="too_long", message="url exceeds 2048 chars"))
    return issues


def validate_all(jobs: list[Job]) -> ValidationReport:
    """Batch validation: counters, duplicate URL count, per-job quality score."""
    report = ValidationReport(checked=len(jobs))
    seen_urls: dict[str, list[str]] = {}
    for job in jobs:
        issues = validate_job(job)
        report.issues.extend(issues)
        for issue in issues:
            report.counters[issue.code] = report.counters.get(issue.code, 0) + 1
        if not issues:
            report.valid += 1
        if job.post_date is not None:
            report.dates_valid += 1
        seen_urls.setdefault(canonicalize_url(job.url), []).append(job.job_id or job.url)
        job.data_quality_score = round(max(0.0, 1.0 - _SCORE_DROP_PER_ISSUE * len(issues)), 2)
    report.duplicate_urls = sum(len(ids) - 1 for ids in seen_urls.values() if len(ids) > 1)
    return report


def calculate_quality_metrics(jobs: list[Job]) -> dict[str, Any]:
    """Calculate summary quality scorecard for a set of jobs."""
    total = len(jobs)
    if not total:
        return {
            "total_records": 0,
            "required_completeness_pct": 0.0,
            "valid_urls_pct": 0.0,
            "valid_dates_pct": 0.0,
            "descriptions_pct": 0.0,
            "skills_coverage_pct": 0.0,
            "unique_urls_pct": 0.0,
            "duplicate_rate_pct": 0.0,
            "it_relevance_pct": 100.0,
            "avg_quality_score": 0.0,
        }

    req_complete = sum(1 for j in jobs if j.job_title and j.company and j.location)
    valid_urls = sum(1 for j in jobs if j.url and _valid_url(j.url))
    valid_dates = sum(1 for j in jobs if j.post_date is not None)
    descriptions = sum(1 for j in jobs if j.description_snippet and clean_text(j.description_snippet))
    skills_count = sum(1 for j in jobs if j.skills and len(j.skills) > 0)

    seen = set()
    dup_urls = 0
    for j in jobs:
        c_url = canonicalize_url(j.url)
        if c_url in seen:
            dup_urls += 1
        else:
            seen.add(c_url)

    scores = [j.data_quality_score for j in jobs if j.data_quality_score is not None]
    avg_score = round(sum(scores) / len(scores), 2) if scores else 1.0

    return {
        "total_records": total,
        "required_completeness_pct": round((req_complete / total) * 100, 1),
        "valid_urls_pct": round((valid_urls / total) * 100, 1),
        "valid_dates_pct": round((valid_dates / total) * 100, 1),
        "descriptions_pct": round((descriptions / total) * 100, 1),
        "skills_coverage_pct": round((skills_count / total) * 100, 1),
        "unique_urls_pct": round(((total - dup_urls) / total) * 100, 1),
        "duplicate_rate_pct": round((dup_urls / total) * 100, 1),
        "it_relevance_pct": 100.0,
        "avg_quality_score": avg_score,
    }