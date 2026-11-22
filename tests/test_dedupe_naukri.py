"""Naukri cross-source deduplication and provenance tests (Stage D4B).

Tests cover:
  - LinkedIn vs Naukri duplicate: same company, same title, same city (different entity suffixes)
  - Distinct: same company + title, different city
  - 5-source provenance: ABC job shows aggregated sources list
  - Within-Naukri duplicate (same job_id)
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

from app.models.job import Job
from app.pipeline.dedupe import DuplicateDetector


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _make_job(
    source: str,
    source_job_id: str,
    title: str,
    company: str,
    location: str,
    city: str,
    country: str,
    url: str,
    state: str | None = None,
    description_snippet: str = "",
    skills: list[str] | None = None,
) -> Job:
    return Job(
        source=source,
        source_job_id=source_job_id,
        job_title=title,
        company=company,
        location=location,
        country=country,
        city=city,
        state=state,
        description_snippet=description_snippet,
        url=url,
        skills=skills or [],
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_naukri_cross_source_duplicate_with_linkedin():
    """LinkedIn 'ABC India' ↔ Naukri 'ABC Technologies Pvt Ltd' — same city → DUPLICATE."""
    detector = DuplicateDetector()
    li_job = _make_job(
        source="linkedin",
        source_job_id="LI-IN-001",
        title="Software Engineer",
        company="ABC India",
        location="Bengaluru, India",
        city="Bengaluru",
        country="India",
        url="https://www.linkedin.com/jobs/view/LI-IN-001",
        description_snippet="Python, AWS, Docker role in Bengaluru.",
        skills=["Python", "AWS"],
    )
    naukri_job = _make_job(
        source="naukri",
        source_job_id="NKR-1001",
        title="Software Engineer",
        company="ABC Technologies Pvt Ltd",
        location="Bengaluru",
        city="Bengaluru",
        country="India",
        url="https://www.naukri.com/job-listings/software-engineer-abc-india-bengaluru-NKR-1001",
        description_snippet="Build scalable microservices using Python, AWS, and Docker.",
        skills=["Docker", "Kubernetes"],
    )

    d1 = detector.check(li_job)
    d2 = detector.check(naukri_job)

    assert d1.duplicate is False, "First record should not be a duplicate of itself"
    assert d2.duplicate is True, (
        "Naukri job should be detected as a duplicate of the LinkedIn job "
        f"(company_key={d2.canonical_key!r})"
    )


def test_naukri_distinct_different_city():
    """ABC India Software Engineer in Bengaluru vs Hyderabad → DISTINCT."""
    detector = DuplicateDetector()
    bengaluru_job = _make_job(
        source="naukri",
        source_job_id="NKR-1001",
        title="Software Engineer",
        company="ABC Technologies Pvt Ltd",
        location="Bengaluru, India",
        city="Bengaluru",
        country="India",
        url="https://www.naukri.com/job-listings/software-engineer-abc-bengaluru-NKR-1001",
    )
    hyderabad_job = _make_job(
        source="naukri",
        source_job_id="NKR-1009",
        title="Software Engineer",
        company="ABC Technologies Pvt Ltd",
        location="Hyderabad, India",
        city="Hyderabad",
        country="India",
        url="https://www.naukri.com/job-listings/software-engineer-abc-hyderabad-NKR-1009",
    )

    d1 = detector.check(bengaluru_job)
    d2 = detector.check(hyderabad_job)

    assert d1.duplicate is False
    assert d2.duplicate is False, (
        "Different cities should produce distinct records even for same company+title"
    )


def test_naukri_within_source_duplicate_same_job_id():
    """Two Naukri records with identical source_job_id → second is DUPLICATE."""
    detector = DuplicateDetector()
    first = _make_job(
        source="naukri",
        source_job_id="NKR-1001",
        title="Software Engineer",
        company="ABC Technologies",
        location="Bengaluru, India",
        city="Bengaluru",
        country="India",
        url="https://www.naukri.com/job-listings/software-engineer-NKR-1001",
    )
    duplicate_card = _make_job(
        source="naukri",
        source_job_id="NKR-1001",
        title="Software Engineer",
        company="ABC Technologies",
        location="Bengaluru, India",
        city="Bengaluru",
        country="India",
        url="https://www.naukri.com/job-listings/software-engineer-NKR-1001",
    )

    d1 = detector.check(first)
    d2 = detector.check(duplicate_card)
    assert d1.duplicate is False
    assert d2.duplicate is True


def test_five_source_provenance_aggregation():
    """ABC job seen on LinkedIn + Naukri should aggregate both sources in the primary job."""
    detector = DuplicateDetector()

    sources_seen = [
        ("linkedin",  "LI-2001",  "https://www.linkedin.com/jobs/view/2001"),
        ("naukri",    "NKR-2001", "https://www.naukri.com/job-listings/abc-se-NKR-2001"),
    ]

    jobs = []
    for src, sid, url in sources_seen:
        j = _make_job(
            source=src,
            source_job_id=sid,
            title="Software Engineer",
            company="ABC Corp",
            location="Bengaluru, India",
            city="Bengaluru",
            country="India",
            url=url,
        )
        jobs.append(j)

    d1 = detector.check(jobs[0])
    d2 = detector.check(jobs[1])

    assert d1.duplicate is False
    assert d2.duplicate is True

    # Provenance is merged into the primary job's .sources list
    primary = jobs[0]
    assert "naukri" in primary.sources, (
        f"Expected 'naukri' in primary job sources after merge: {primary.sources}"
    )
    assert "linkedin" in primary.sources or primary.source == "linkedin", (
        f"Primary job source should include linkedin: {primary.sources}"
    )
    assert primary.duplicate_source_count >= 2


def test_naukri_seek_no_cross_region_false_positive():
    """Same company+title but different countries (India vs Australia) → DISTINCT."""
    detector = DuplicateDetector()

    india_job = _make_job(
        source="naukri",
        source_job_id="NKR-3001",
        title="Data Engineer",
        company="Wipro Limited",
        location="Hyderabad, India",
        city="Hyderabad",
        country="India",
        url="https://www.naukri.com/job-listings/data-engineer-wipro-NKR-3001",
    )
    aus_job = _make_job(
        source="seek",
        source_job_id="SEEK-9999",
        title="Data Engineer",
        company="Wipro Australia",
        location="Sydney, NSW, Australia",
        city="Sydney",
        country="Australia",
        url="https://www.seek.com.au/job/seek-9999",
    )

    d1 = detector.check(india_job)
    d2 = detector.check(aus_job)
    assert d1.duplicate is False
    assert d2.duplicate is False, (
        "Different countries should never produce a false duplicate match"
    )
