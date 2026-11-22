"""Offline unit and integration tests for We Work Remotely adapter (Stage D4C)."""
from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from app.core.config import RateLimitConfig
from app.pipeline.remote_scope import (
    SCOPE_UNKNOWN,
    SCOPE_US_ONLY,
    SCOPE_WORLDWIDE,
)
from app.sources.selectors import check_selector_health, load_selectors
from app.sources.weworkremotely import (
    WWRJobsSource,
    WWRSettings,
    build_category_url,
)
from app.sources.weworkremotely_parser import parse_job_detail, parse_jobs_page
from run import SmartFakeFetcher

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "weworkremotely"
JOBS_PAGE_HTML = (FIXTURE_DIR / "jobs_page.html").read_text(encoding="utf-8")


def test_build_category_url():
    assert build_category_url("remote-programming-jobs") == (
        "https://weworkremotely.com/categories/remote-programming-jobs"
    )
    assert build_category_url("/remote-devops-sysadmin-jobs/") == (
        "https://weworkremotely.com/categories/remote-devops-sysadmin-jobs"
    )
    with pytest.raises(ValueError):
        build_category_url("  ")


def test_parse_jobs_page_fixture():
    selectors = load_selectors("weworkremotely")
    records, stats = parse_jobs_page(JOBS_PAGE_HTML, selectors)

    assert stats.cards == 11
    assert len(records) == 11

    r1 = records[0]
    assert r1["source_job_id"] == "senior-frontend-developer"
    assert r1["job_title"] == "Senior Frontend Developer"
    assert r1["company"] == "BrightHire"
    assert r1["location"] == "Remote - United States"
    assert "bright-hire/senior-frontend-developer" in r1["url"]
    assert r1["url"].startswith("https://weworkremotely.com/remote-jobs/")  # relative hrefs absolutized
    assert r1["raw_post_date"] == "3 days ago"
    assert r1["workplace_type"] == "remote"


def test_parse_jobs_page_alternate_markup():
    alt_html = """
    <li class="new">
      <a class="preventLink" href="/remote-jobs/acme-corp/platform-engineer">
        <span class="feature__job-info__company">Acme Corp</span>
        <span class="feature__job-info__title">Platform Engineer</span>
        <div class="feature__job-info__footer">
          <span class="feature__job-info__footer__location">Remote - United States</span>
          <span class="feature__job-info__footer__time">2 days ago</span>
        </div>
      </a>
    </li>
    <li class="new">
      <a class="preventLink" href="/remote-jobs/beta-labs/devops-engineer">
        <span class="feature__job-info__company">Beta Labs</span>
        <span class="feature__job-info__title">DevOps Engineer</span>
        <div class="feature__job-info__footer">
          <span class="feature__job-info__footer__location">Anywhere in the World</span>
        </div>
      </a>
    </li>
    """
    selectors = load_selectors("weworkremotely")
    records, stats = parse_jobs_page(alt_html, selectors)
    assert len(records) == 2
    assert records[0]["job_title"] == "Platform Engineer"
    assert records[1]["location"] == "Anywhere in the World"
    assert records[1]["raw_post_date"] is None  # missing optional field


def test_parse_job_detail():
    detail_html = """
    <div class="job_description">
      Acme Corp is hiring a Platform Engineer (remote, US) using Kubernetes, Terraform, and AWS.
    </div>
    <div class="job_detail"><span>Job type</span><span>Full Time</span></div>
    <div class="job_detail"><span>Compensation</span><span>$140,000 - $170,000 / year</span></div>
    <div class="job_detail"><span>Category</span><span>DevOps</span></div>
    """
    selectors = load_selectors("weworkremotely")
    extras = parse_job_detail(detail_html, selectors)
    assert "Kubernetes, Terraform" in extras["description_snippet"]
    assert extras["employment_type"] == "Full Time"
    assert extras["salary_text"] == "$140,000 - $170,000 / year"


def test_parse_job_detail_label_matching_ignores_other_rows():
    """The 'Category' row must never be picked up as Job type / Compensation."""
    detail_html = """
    <div class="job_description">A remote role with a real description.</div>
    <div class="job_detail"><span>Category</span><span>Backend</span></div>
    <div class="job_detail"><span>Work from home</span><span>Yes</span></div>
    <div class="job_detail"><span>Region</span><span>USA / Canada</span></div>
    """
    selectors = load_selectors("weworkremotely")
    extras = parse_job_detail(detail_html, selectors)
    assert extras.get("employment_type") is None
    assert extras.get("salary_text") is None


def test_selector_health_weworkremotely():
    selectors = load_selectors("weworkremotely")
    report = check_selector_health(JOBS_PAGE_HTML, selectors)
    assert len(report.fields) == 9
    assert report.healthy == len(report.fields)


def test_normalize_wwr_raw():
    settings = WWRSettings()
    selectors = load_selectors("weworkremotely")
    rate_limit = RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0)
    source = WWRJobsSource(settings, selectors, rate_limit=rate_limit)

    raw = {
        "source_job_id": "senior-frontend-developer",
        "job_title": "Senior Frontend Developer",
        "company": "BrightHire",
        "location": "Remote - United States",
        "description_snippet": "Senior Frontend Developer role using React, TypeScript, and CSS.",
        "raw_post_date": "3 days ago",
        "url": "https://weworkremotely.com/remote-jobs/bright-hire/senior-frontend-developer",
        "workplace_type": "remote",
        "employment_type": "Full Time",
    }

    job = source.normalize(raw)
    assert job.source == "weworkremotely"
    assert job.source_job_id == "senior-frontend-developer"
    assert job.job_title == "Senior Frontend Developer"
    assert job.country == "United States"
    assert job.city is None
    assert job.remote_scope == SCOPE_US_ONLY
    assert job.workplace_type == "remote"
    assert job.employment_type == "full time"  # lowercased, separators untouched


def test_normalize_wwr_worldwide_scope():
    settings = WWRSettings()
    selectors = load_selectors("weworkremotely")
    rate_limit = RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0)
    source = WWRJobsSource(settings, selectors, rate_limit=rate_limit)

    raw = {
        "source_job_id": "senior-software-engineer",
        "job_title": "Senior Software Engineer",
        "company": "Polaris Health",
        "location": "Anywhere in the World",
        "url": "https://weworkremotely.com/remote-jobs/polaris-health/senior-software-engineer",
        "workplace_type": "remote",
    }
    job = source.normalize(raw)
    assert job.country is None
    assert job.remote_scope == SCOPE_WORLDWIDE


def test_normalize_wwr_bare_remote_unknown_scope():
    settings = WWRSettings()
    selectors = load_selectors("weworkremotely")
    rate_limit = RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0)
    source = WWRJobsSource(settings, selectors, rate_limit=rate_limit)

    raw = {
        "source_job_id": "platform-engineer",
        "job_title": "Platform Engineer",
        "company": "Ridge Systems",
        "location": "Remote",
        "url": "https://weworkremotely.com/remote-jobs/ridge-systems/platform-engineer",
        "workplace_type": "remote",
    }
    job = source.normalize(raw)
    assert job.country is None
    assert job.remote_scope == SCOPE_UNKNOWN


def test_wwr_adapter_search_fixture_card_mode():
    async def _async_test():
        settings = WWRSettings()
        settings.description = {"mode": "card"}
        selectors = load_selectors("weworkremotely")
        rate_limit = RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0, concurrency=1, max_retries=0)
        fetcher = SmartFakeFetcher(JOBS_PAGE_HTML, source_id="weworkremotely")

        source = WWRJobsSource(
            settings,
            selectors,
            rate_limit=rate_limit,
            max_jobs_per_query=10,
            max_pages=1,
            fetcher=fetcher,
        )

        records = await source.search({"keywords": None, "limit": 10})
        # 11 cards in the fixture; the duplicate URL card is dropped inside the adapter.
        assert len(records) == 10
        assert any(r["source_job_id"] == "senior-frontend-developer" for r in records)
        # duplicate URL must appear exactly once
        urls = [r["url"] for r in records]
        assert urls.count(urls[0]) == 1
        # card mode: no detail enrichment
        assert all(r.get("employment_type") is None for r in records)

    asyncio.run(_async_test())


def test_wwr_adapter_search_fixture_detail_mode():
    async def _async_test():
        settings = WWRSettings()
        settings.description = {"mode": "detail"}
        selectors = load_selectors("weworkremotely")
        rate_limit = RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0, concurrency=1, max_retries=0)
        fetcher = SmartFakeFetcher(JOBS_PAGE_HTML, source_id="weworkremotely")

        source = WWRJobsSource(
            settings,
            selectors,
            rate_limit=rate_limit,
            max_jobs_per_query=10,
            max_pages=1,
            fetcher=fetcher,
        )

        records = await source.search({"keywords": None, "limit": 10})
        assert len(records) == 10
        frontend = next(r for r in records if r["source_job_id"] == "senior-frontend-developer")
        assert frontend["employment_type"] == "Full Time"
        assert frontend["salary_text"] == "$150,000 - $180,000 / year"
        assert "design system" in frontend["description_snippet"]

    asyncio.run(_async_test())


def test_wwr_health_check_fixture_selector_match():
    """health_check semantics: selector report must be fully healthy."""
    selectors = load_selectors("weworkremotely")
    report = check_selector_health(JOBS_PAGE_HTML, selectors)
    assert report.healthy == 9