"""Offline unit and integration tests for JobStreet source adapter (Stage D3)."""
from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from app.core.config import RateLimitConfig
from app.sources.jobstreet import (
    JobStreetJobsSource,
    JobStreetSettings,
    build_search_url,
)
from app.sources.jobstreet_parser import parse_job_detail, parse_jobs_page
from app.sources.selectors import check_selector_health, load_selectors
from run import SmartFakeFetcher

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "jobstreet"
JOBS_PAGE_HTML = (FIXTURE_DIR / "jobs_page.html").read_text(encoding="utf-8")


def test_build_search_url():
    url1 = build_search_url("software engineer")
    assert "q=software+engineer" in url1
    assert "jobstreet.com.sg/jobs" in url1

    url2 = build_search_url("frontend", location="Singapore", page=2)
    assert "q=frontend" in url2
    assert "l=Singapore" in url2
    assert "pg=2" in url2


def test_parse_jobs_page_fixture():
    selectors = load_selectors("jobstreet")
    records, stats = parse_jobs_page(JOBS_PAGE_HTML, selectors)

    assert stats.cards == 8
    assert len(records) == 8

    r1 = records[0]
    assert r1["source_job_id"] == "JS-9001"
    assert r1["job_title"] == "Software Engineer"
    assert r1["company"] == "GovTech Singapore"
    assert "Singapore" in r1["location"]
    assert "jobstreet.com.sg/job/js-9001" in r1["url"]
    assert r1["salary_text"] == "SGD 6,000 - 9,000"


def test_parse_jobs_page_alternate_markup():
    alt_html = """
    <div class="job-card">
      <a class="job-title" href="https://www.jobstreet.com.sg/job/alt-1">DevOps Engineer</a>
      <span class="company-name">CloudCorp</span>
      <span class="location">Singapore</span>
      <span class="posted-date">1 day ago</span>
    </div>
    """
    selectors = load_selectors("jobstreet")
    records, stats = parse_jobs_page(alt_html, selectors)
    assert len(records) == 1
    assert records[0]["job_title"] == "DevOps Engineer"
    assert records[0]["company"] == "CloudCorp"


def test_missing_optional_fields():
    selectors = load_selectors("jobstreet")
    records, _ = parse_jobs_page(JOBS_PAGE_HTML, selectors)
    no_salary_job = next(r for r in records if r["source_job_id"] == "JS-9007")
    assert no_salary_job["job_title"] == "Cloud Engineer"
    assert no_salary_job["salary_text"] is None


def test_parse_job_detail():
    detail_html = """
    <div data-automation="jobDescription" class="job-description">
      Grab Singapore is hiring a Frontend Developer using React, TypeScript, and Redux.
    </div>
    <span data-automation="jobWorkType">Full-time</span>
    <span data-automation="jobWorkplaceType">Hybrid</span>
    <span data-automation="jobSalary">SGD 6,500 - 8,500</span>
    """
    selectors = load_selectors("jobstreet")
    extras = parse_job_detail(detail_html, selectors)
    assert "React, TypeScript" in extras["description_snippet"]
    assert extras["employment_type"] == "Full-time"
    assert extras["workplace_type"] == "Hybrid"
    assert extras["salary_text"] == "SGD 6,500 - 8,500"


def test_selector_health_jobstreet():
    selectors = load_selectors("jobstreet")
    report = check_selector_health(JOBS_PAGE_HTML, selectors)
    assert len(report.fields) >= 7
    assert report.healthy == len(report.fields)


def test_normalize_jobstreet_raw():
    settings = JobStreetSettings()
    selectors = load_selectors("jobstreet")
    rate_limit = RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0)
    source = JobStreetJobsSource(settings, selectors, rate_limit=rate_limit)

    raw = {
        "source_job_id": "JS-9001",
        "job_title": "Software Engineer",
        "company": "GovTech Singapore",
        "location": "Singapore",
        "description_snippet": "Software Engineer role with Python, AWS, Docker and React.",
        "raw_post_date": "2d ago",
        "url": "https://www.jobstreet.com.sg/job/js-9001",
        "employment_type": "Full-time",
        "workplace_type": "Hybrid",
    }

    job = source.normalize(raw)
    assert job.source == "jobstreet"
    assert job.source_job_id == "JS-9001"
    assert job.job_title == "Software Engineer"
    assert job.company == "GovTech Singapore"
    assert "Singapore" in job.location
    assert "Python" in job.skills
    assert "AWS" in job.skills
    assert job.workplace_type == "hybrid"
    assert job.employment_type == "full-time"


def test_jobstreet_adapter_search_fixture():
    async def _async_test():
        settings = JobStreetSettings()
        settings.description = {"mode": "detail"}
        selectors = load_selectors("jobstreet")
        rate_limit = RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0, concurrency=1, max_retries=0)
        fetcher = SmartFakeFetcher(JOBS_PAGE_HTML, source_id="jobstreet")

        source = JobStreetJobsSource(
            settings,
            selectors,
            rate_limit=rate_limit,
            max_jobs_per_query=10,
            max_pages=1,
            fetcher=fetcher,
        )

        records = await source.search({"keywords": None, "limit": 10})
        assert len(records) > 0
        assert any(r["source_job_id"] == "JS-9001" for r in records)

    asyncio.run(_async_test())
