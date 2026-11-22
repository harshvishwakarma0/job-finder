"""Offline unit and integration tests for Naukri India source adapter (Stage D4B)."""
from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from app.core.config import RateLimitConfig
from app.sources.naukri import (
    NaukriJobsSource,
    NaukriSettings,
    build_search_url,
)
from app.sources.naukri_parser import (
    extract_naukri_job_id,
    parse_job_detail,
    parse_jobs_page,
)
from app.sources.selectors import check_selector_health, load_selectors
from app.pipeline.normalize import parse_location
from run import SmartFakeFetcher

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "naukri"
JOBS_PAGE_HTML = (FIXTURE_DIR / "jobs_page.html").read_text(encoding="utf-8")

FAST_RATE = RateLimitConfig(
    min_delay_seconds=0.0, max_delay_seconds=0.0, concurrency=1, max_retries=0
)


# --- URL Builder -----------------------------------------------------------

def test_build_search_url_basic():
    url = build_search_url("software engineer")
    assert "naukri.com" in url
    assert "software-engineer" in url


def test_build_search_url_with_location_and_page():
    url = build_search_url("backend developer", location="Bengaluru", page=2)
    assert "bengaluru" in url.lower()
    assert "pg=2" in url


def test_build_search_url_no_keywords():
    url = build_search_url(None, location="Mumbai")
    assert "naukri.com" in url
    assert "mumbai" in url.lower()


# --- Parser ----------------------------------------------------------------

def test_parse_jobs_page_fixture():
    selectors = load_selectors("naukri")
    records, stats = parse_jobs_page(JOBS_PAGE_HTML, selectors)

    # Fixture has 10 cards (incl. duplicate job-id and HR role and distinct Hyderabad card)
    assert stats.cards == 10
    assert len(records) == 10

    r1 = records[0]
    assert r1["source_job_id"] == "NKR-1001"
    assert r1["job_title"] == "Software Engineer"
    assert "ABC Technologies" in r1["company"]
    assert "Bengaluru" in r1["location"]
    assert "naukri.com" in r1["url"]
    assert r1["salary_text"] == "INR 15,00,000 - 20,00,000 PA"


def test_parse_jobs_page_alternate_markup():
    alt_html = """
    <article data-job-id="NKR-ALT-01" class="jobTuple">
      <a class="title" href="https://www.naukri.com/job-listings/devops-NKR-ALT-01">DevOps Engineer</a>
      <a class="subTitle">CloudCorp India Pvt Ltd</a>
      <li class="location">Hyderabad</li>
      <span class="job-post-day">Just now</span>
    </article>
    """
    selectors = load_selectors("naukri")
    records, stats = parse_jobs_page(alt_html, selectors)
    assert len(records) == 1
    assert records[0]["job_title"] == "DevOps Engineer"
    assert records[0]["source_job_id"] == "NKR-ALT-01"


def test_parse_jobs_page_missing_optional_fields():
    """Cards missing optional fields should still parse; required url/title stay."""
    minimal_html = """
    <article data-job-id="NKR-MIN-01" class="jobTuple">
      <a class="title" href="https://www.naukri.com/job-listings/engineer-NKR-MIN-01">Engineer</a>
      <a class="subTitle">Some Firm</a>
      <li class="location">Pune</li>
    </article>
    """
    selectors = load_selectors("naukri")
    records, _ = parse_jobs_page(minimal_html, selectors)
    assert len(records) == 1
    assert records[0]["salary_text"] is None
    assert records[0]["employment_type"] is None
    assert records[0]["raw_post_date"] is None


def test_parse_job_detail():
    from tests.fixtures.naukri.detail_pages import _NAUKRI_DETAIL_FIXTURES
    selectors = load_selectors("naukri")
    detail_html = _NAUKRI_DETAIL_FIXTURES["NKR-1001"]
    extras = parse_job_detail(detail_html, selectors)
    assert "description_snippet" in extras
    desc = extras["description_snippet"]
    assert len(desc) > 20
    assert "Python" in desc or "microservice" in desc.lower()


def test_parse_empty_page():
    selectors = load_selectors("naukri")
    records, stats = parse_jobs_page("", selectors)
    assert records == []
    assert "no job cards matched" in stats.diagnostics[0]


# --- Selector Health -------------------------------------------------------

def test_selector_health_10_of_10():
    selectors = load_selectors("naukri")
    report = check_selector_health(JOBS_PAGE_HTML, selectors)
    # All 10 configured selector fields should match the fixture
    assert report.healthy == len(report.fields), (
        f"Unhealthy fields: {[f.field for f in report.fields if not f.ok]}"
    )
    assert len(report.fields) == 10


# --- Normalize + Location --------------------------------------------------

def test_normalize_required_fields():
    selectors = load_selectors("naukri")
    records, _ = parse_jobs_page(JOBS_PAGE_HTML, selectors)
    r = records[0]
    source = NaukriJobsSource(
        NaukriSettings(),
        selectors,
        rate_limit=FAST_RATE,
    )
    job = source.normalize(r)
    assert job.source == "naukri"
    assert job.job_title == "Software Engineer"
    assert job.company
    assert job.url


def test_india_location_bengaluru_alias():
    loc = parse_location("Bengaluru, India")
    assert loc.city == "Bengaluru"
    assert loc.country == "India"


def test_india_location_bangalore_alias_normalized():
    loc = parse_location("Bangalore, India")
    assert loc.city == "Bengaluru"  # alias normalisation
    assert loc.country == "India"


def test_india_location_gurugram_alias():
    loc = parse_location("Gurgaon, India")
    assert loc.city == "Gurugram"


def test_india_location_delhi_ncr():
    loc = parse_location("Delhi NCR")
    # Delhi NCR → city = Delhi (alias), country = None (NCR not in _COUNTRY_NAMES)
    assert loc.city == "Delhi"


def test_india_location_india_only():
    loc = parse_location("India")
    assert loc.country == "India"
    assert loc.city is None


# --- Skills extraction -----------------------------------------------------

def test_skills_extracted_from_description():
    from tests.fixtures.naukri.detail_pages import _NAUKRI_DETAIL_FIXTURES
    selectors = load_selectors("naukri")
    detail_html = _NAUKRI_DETAIL_FIXTURES["NKR-1002"]
    extras = parse_job_detail(detail_html, selectors)

    raw = {
        "source_job_id": "NKR-1002",
        "job_title": "Backend Developer",
        "company": "Infosys",
        "location": "Pune, India",
        "url": "https://www.naukri.com/job-listings/backend-developer-NKR-1002",
        **extras,
    }
    source = NaukriJobsSource(NaukriSettings(), selectors, rate_limit=FAST_RATE)
    job = source.normalize(raw)
    assert len(job.skills) > 0
    skills_lower = [s.lower() for s in job.skills]
    assert any(s in skills_lower for s in ["java", "spring", "postgresql", "kubernetes"])


# --- Adapter fixture search ------------------------------------------------

def test_adapter_search_fixture_mode():
    selectors = load_selectors("naukri")
    settings = NaukriSettings(
        location={"country": "India", "city": "Bengaluru"},
        keywords=["software engineer"],
        description={"mode": "card"},
    )
    source = NaukriJobsSource(
        settings,
        selectors,
        rate_limit=FAST_RATE,
        max_jobs_per_query=10,
        max_pages=1,
        fetcher=SmartFakeFetcher(JOBS_PAGE_HTML, source_id="naukri"),
    )
    query = {"keywords": ["software engineer"], "location": "India", "limit": 10}
    records = asyncio.run(source.search(query))
    assert len(records) >= 5
    titles = [r["job_title"] for r in records]
    assert "Software Engineer" in titles
