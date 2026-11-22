"""Offline unit and integration tests for MyCareersFuture source adapter (Stage D2)."""
from __future__ import annotations

from pathlib import Path

import pytest

from app.core.config import RateLimitConfig
from app.sources.mycareersfuture import (
    MyCareersFutureJobsSource,
    MyCareersFutureSettings,
    build_search_url,
)
from app.sources.mycareersfuture_parser import parse_job_detail, parse_jobs_page
from app.sources.selectors import check_selector_health, load_selectors
from run import SmartFakeFetcher

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "mycareersfuture"
JOBS_PAGE_HTML = (FIXTURE_DIR / "jobs_page.html").read_text(encoding="utf-8")


def test_build_search_url():
    url1 = build_search_url("software engineer")
    assert "search=software+engineer" in url1
    assert "mycareersfuture.gov.sg/search" in url1

    url2 = build_search_url(["python", "developer"], page=2)
    assert "search=python+developer" in url2
    assert "page=2" in url2


def test_parse_jobs_page_fixture():
    selectors = load_selectors("mycareersfuture")
    records, stats = parse_jobs_page(JOBS_PAGE_HTML, selectors)

    assert stats.cards == 8
    assert stats.skipped_empty == 1
    assert len(records) == 7

    r1 = records[0]
    assert r1["source_job_id"] == "MCF-5001"
    assert r1["job_title"] == "Software Engineer"
    assert r1["company"] == "GovTech Singapore"
    assert "Singapore" in r1["location"]
    assert "mycareersfuture.gov.sg/job/mcf-5001" in r1["url"]
    assert r1["salary_text"] == "SGD 6,000 - 9,000"


def test_parse_jobs_page_alternate_markup():
    alt_html = """
    <div class="job-card">
      <a class="job-card-link" href="https://www.mycareersfuture.gov.sg/job/alt-1">Lead Architect</a>
      <span class="job-title">Lead Architect</span>
      <p class="company-name">Fintech SG</p>
      <span class="location">Singapore</span>
      <span class="posted-date">1 day ago</span>
    </div>
    """
    selectors = load_selectors("mycareersfuture")
    records, stats = parse_jobs_page(alt_html, selectors)
    assert len(records) == 1
    assert records[0]["job_title"] == "Lead Architect"
    assert records[0]["company"] == "Fintech SG"


def test_missing_optional_fields():
    selectors = load_selectors("mycareersfuture")
    records, _ = parse_jobs_page(JOBS_PAGE_HTML, selectors)
    no_salary_job = next(r for r in records if r["source_job_id"] == "MCF-5006")
    assert no_salary_job["job_title"] == "Cloud Architect"
    assert no_salary_job["salary_text"] is None


def test_parse_job_detail():
    detail_html = """
    <div data-testid="job-description" class="job-description">
      GovTech is looking for a Python and AWS cloud engineer with Kubernetes experience.
    </div>
    <span data-testid="employment-type">Full-time</span>
    <span data-testid="workplace-type">Hybrid</span>
    <span data-testid="salary">SGD 6,000 - 9,000</span>
    """
    selectors = load_selectors("mycareersfuture")
    extras = parse_job_detail(detail_html, selectors)
    assert "Python and AWS" in extras["description_snippet"]
    assert extras["employment_type"] == "Full-time"
    assert extras["workplace_type"] == "Hybrid"
    assert extras["salary_text"] == "SGD 6,000 - 9,000"


def test_selector_health_mycareersfuture():
    selectors = load_selectors("mycareersfuture")
    report = check_selector_health(JOBS_PAGE_HTML, selectors)
    assert len(report.fields) >= 7
    assert report.healthy == len(report.fields)


def test_normalize_mycareersfuture_raw():
    settings = MyCareersFutureSettings()
    selectors = load_selectors("mycareersfuture")
    rate_limit = RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0)
    source = MyCareersFutureJobsSource(settings, selectors, rate_limit=rate_limit)

    raw = {
        "source_job_id": "MCF-5001",
        "job_title": "Software Engineer",
        "company": "GovTech Singapore",
        "location": "Singapore (Hybrid)",
        "description_snippet": "Full-stack role with Python, Docker and AWS cloud microservices.",
        "raw_post_date": "Posted 2 days ago",
        "url": "https://www.mycareersfuture.gov.sg/job/mcf-5001",
        "employment_type": "Full-time",
        "workplace_type": "Hybrid",
    }

    job = source.normalize(raw)
    assert job.source == "mycareersfuture"
    assert job.source_job_id == "MCF-5001"
    assert job.job_title == "Software Engineer"
    assert job.company == "GovTech Singapore"
    assert "Singapore" in job.location
    assert "Python" in job.skills
    assert "AWS" in job.skills
    assert "Docker" in job.skills
    assert job.workplace_type == "hybrid"
    assert job.employment_type == "full-time"


def test_mycareersfuture_adapter_search_fixture():
    import asyncio

    async def _async_test():
        settings = MyCareersFutureSettings()
        settings.description = {"mode": "detail"}
        selectors = load_selectors("mycareersfuture")
        rate_limit = RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0, concurrency=1, max_retries=0)
        fetcher = SmartFakeFetcher(JOBS_PAGE_HTML, source_id="mycareersfuture")

        source = MyCareersFutureJobsSource(
            settings,
            selectors,
            rate_limit=rate_limit,
            max_jobs_per_query=10,
            max_pages=1,
            fetcher=fetcher,
        )

        records = await source.search({"keywords": None, "limit": 10})
        assert len(records) > 0
        assert any(r["source_job_id"] == "MCF-5001" for r in records)

    asyncio.run(_async_test())
