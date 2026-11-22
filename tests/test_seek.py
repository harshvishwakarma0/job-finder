"""Offline unit and integration tests for SEEK Australia source adapter (Stage D4A)."""
from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from app.core.config import RateLimitConfig
from app.sources.seek import (
    SeekJobsSource,
    SeekSettings,
    build_search_url,
)
from app.sources.seek_parser import parse_job_detail, parse_jobs_page
from app.sources.selectors import check_selector_health, load_selectors
from run import SmartFakeFetcher

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "seek"
JOBS_PAGE_HTML = (FIXTURE_DIR / "jobs_page.html").read_text(encoding="utf-8")


def test_build_search_url():
    url1 = build_search_url("software engineer")
    assert "keywords=software+engineer" in url1
    assert "seek.com.au/jobs" in url1

    url2 = build_search_url("backend", location="Australia", page=2)
    assert "keywords=backend" in url2
    assert "where=Australia" in url2
    assert "page=2" in url2


def test_parse_jobs_page_fixture():
    selectors = load_selectors("seek")
    records, stats = parse_jobs_page(JOBS_PAGE_HTML, selectors)

    assert stats.cards == 8
    assert len(records) == 8

    r1 = records[0]
    assert r1["source_job_id"] == "SEEK-8001"
    assert r1["job_title"] == "Software Engineer"
    assert r1["company"] == "ABC Pty Ltd"
    assert "Sydney, NSW, Australia" in r1["location"]
    assert "seek.com.au/job/seek-8001" in r1["url"]
    assert r1["salary_text"] == "AUD 120,000 - 150,000"


def test_parse_jobs_page_alternate_markup():
    alt_html = """
    <article data-automation="normalJob" data-job-id="alt-1" class="job-card">
      <a data-automation="jobTitle" class="job-title" href="https://www.seek.com.au/job/alt-1">DevOps Engineer</a>
      <a data-automation="jobCompany" class="company-name">CloudCorp AU</a>
      <span data-automation="jobLocation" class="location">Melbourne, VIC, Australia</span>
      <span data-automation="jobListingDate" class="posted-date">1 day ago</span>
    </article>
    """
    selectors = load_selectors("seek")
    records, stats = parse_jobs_page(alt_html, selectors)
    assert len(records) == 1
    assert records[0]["job_title"] == "DevOps Engineer"
    assert records[0]["company"] == "CloudCorp AU"


def test_missing_optional_fields():
    selectors = load_selectors("seek")
    records, _ = parse_jobs_page(JOBS_PAGE_HTML, selectors)
    no_salary_job = next(r for r in records if r["source_job_id"] == "SEEK-8007")
    assert no_salary_job["job_title"] == "Cybersecurity Engineer"
    assert no_salary_job["salary_text"] is None


def test_parse_job_detail():
    detail_html = """
    <div data-automation="jobDescription" class="job-description">
      Xero AU is hiring a Remote Frontend Developer using React, TypeScript, and Redux.
    </div>
    <span data-automation="jobWorkType">Full-time</span>
    <span data-automation="jobWorkplaceType">Remote</span>
    <span data-automation="jobSalary">AUD 115,000 - 145,000</span>
    """
    selectors = load_selectors("seek")
    extras = parse_job_detail(detail_html, selectors)
    assert "React, TypeScript" in extras["description_snippet"]
    assert extras["employment_type"] == "Full-time"
    assert extras["workplace_type"] == "Remote"
    assert extras["salary_text"] == "AUD 115,000 - 145,000"


def test_selector_health_seek():
    selectors = load_selectors("seek")
    report = check_selector_health(JOBS_PAGE_HTML, selectors)
    assert len(report.fields) >= 7
    assert report.healthy == len(report.fields)


def test_normalize_seek_raw():
    settings = SeekSettings()
    selectors = load_selectors("seek")
    rate_limit = RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0)
    source = SeekJobsSource(settings, selectors, rate_limit=rate_limit)

    raw = {
        "source_job_id": "SEEK-8001",
        "job_title": "Software Engineer",
        "company": "ABC Pty Ltd",
        "location": "Sydney, NSW, Australia",
        "description_snippet": "Software Engineer role with Python, AWS, Docker and React.",
        "raw_post_date": "2d ago",
        "url": "https://www.seek.com.au/job/seek-8001",
        "employment_type": "Full-time",
        "workplace_type": "Hybrid",
    }

    job = source.normalize(raw)
    assert job.source == "seek"
    assert job.source_job_id == "SEEK-8001"
    assert job.job_title == "Software Engineer"
    assert job.company == "ABC Pty Ltd"
    assert job.country == "Australia"
    assert job.city == "Sydney"
    assert job.state == "NSW"
    assert "Python" in job.skills
    assert "AWS" in job.skills
    assert job.workplace_type == "hybrid"
    assert job.employment_type == "full-time"


def test_seek_adapter_search_fixture():
    async def _async_test():
        settings = SeekSettings()
        settings.description = {"mode": "detail"}
        selectors = load_selectors("seek")
        rate_limit = RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0, concurrency=1, max_retries=0)
        fetcher = SmartFakeFetcher(JOBS_PAGE_HTML, source_id="seek")

        source = SeekJobsSource(
            settings,
            selectors,
            rate_limit=rate_limit,
            max_jobs_per_query=10,
            max_pages=1,
            fetcher=fetcher,
        )

        records = await source.search({"keywords": None, "limit": 10})
        assert len(records) > 0
        assert any(r["source_job_id"] == "SEEK-8001" for r in records)

    asyncio.run(_async_test())
