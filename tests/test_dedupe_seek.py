"""SEEK cross-source deduplication, provenance retention, and distinct state opening tests (Stage D4A)."""
from __future__ import annotations

import asyncio
from pathlib import Path

from app.core.config import RateLimitConfig, load_config
from app.models.job import Job
from app.pipeline.dedupe import DuplicateDetector
from app.sources.jobstreet import JobStreetJobsSource, JobStreetSettings
from app.sources.linkedin import LinkedInJobsSource, LinkedInSettings
from app.sources.mycareersfuture import MyCareersFutureJobsSource, MyCareersFutureSettings
from app.sources.seek import SeekJobsSource, SeekSettings
from app.sources.selectors import load_selectors
from run import SmartFakeFetcher

LINKEDIN_FIXTURE = (Path(__file__).parent / "fixtures" / "linkedin" / "jobs_page.html").read_text(encoding="utf-8")
MCF_FIXTURE = (Path(__file__).parent / "fixtures" / "mycareersfuture" / "jobs_page.html").read_text(encoding="utf-8")
JOBSTREET_FIXTURE = (Path(__file__).parent / "fixtures" / "jobstreet" / "jobs_page.html").read_text(encoding="utf-8")
SEEK_FIXTURE = (Path(__file__).parent / "fixtures" / "seek" / "jobs_page.html").read_text(encoding="utf-8")


def test_seek_cross_source_duplicate_with_linkedin():
    detector = DuplicateDetector()
    j1 = Job(
        source="linkedin",
        source_job_id="LI-1001",
        job_title="Software Engineer",
        company="ABC Pte Ltd",
        location="Sydney, NSW, Australia",
        country="Australia",
        city="Sydney",
        state="NSW",
        description_snippet="Python and AWS role in Sydney.",
        url="https://www.linkedin.com/jobs/view/1001",
        skills=["Python", "AWS"],
    )
    j2 = Job(
        source="seek",
        source_job_id="SEEK-8001",
        job_title="Software Engineer",
        company="ABC Pty Ltd",
        location="Sydney, NSW, Australia",
        country="Australia",
        city="Sydney",
        state="NSW",
        description_snippet="Python, AWS, and Docker role in Sydney.",
        url="https://www.seek.com.au/job/seek-8001",
        skills=["Docker"],
    )

    d1 = detector.check(j1)
    d2 = detector.check(j2)

    assert d1.duplicate is False
    assert d2.duplicate is True
    assert d2.reason in ("duplicate_similarity", "duplicate_fingerprint")

    # Provenance retention
    assert j1.duplicate_source_count == 2
    assert "linkedin" in j1.sources
    assert "seek" in j1.sources
    assert "https://www.seek.com.au/job/seek-8001" in j1.source_urls
    assert "Docker" in j1.skills


def test_seek_distinct_openings_across_states():
    detector = DuplicateDetector()
    j1 = Job(source="seek", source_job_id="SEEK-8001", job_title="Software Engineer", company="ABC Pty Ltd", location="Sydney, NSW, Australia", country="Australia", city="Sydney", state="NSW", url="https://www.seek.com.au/job/seek-8001")
    j2 = Job(source="seek", source_job_id="SEEK-8003", job_title="Software Engineer", company="ABC Pty Ltd", location="Melbourne, VIC, Australia", country="Australia", city="Melbourne", state="VIC", url="https://www.seek.com.au/job/seek-8003")

    d1 = detector.check(j1)
    d2 = detector.check(j2)

    assert d1.duplicate is False
    assert d2.duplicate is False  # Preserved distinct across Sydney vs Melbourne!


def test_four_source_duplicate_provenance_retention():
    config = load_config()
    fast_rate = RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0, concurrency=1, max_retries=0)

    detector = DuplicateDetector()
    li_source = LinkedInJobsSource(LinkedInSettings(), load_selectors("linkedin"), rate_limit=fast_rate, max_jobs_per_query=10, fetcher=SmartFakeFetcher(LINKEDIN_FIXTURE, source_id="linkedin"))
    mcf_source = MyCareersFutureJobsSource(MyCareersFutureSettings(), load_selectors("mycareersfuture"), rate_limit=fast_rate, max_jobs_per_query=10, fetcher=SmartFakeFetcher(MCF_FIXTURE, source_id="mycareersfuture"))
    js_source = JobStreetJobsSource(JobStreetSettings(), load_selectors("jobstreet"), rate_limit=fast_rate, max_jobs_per_query=10, fetcher=SmartFakeFetcher(JOBSTREET_FIXTURE, source_id="jobstreet"))
    seek_source = SeekJobsSource(SeekSettings(), load_selectors("seek"), rate_limit=fast_rate, max_jobs_per_query=10, fetcher=SmartFakeFetcher(SEEK_FIXTURE, source_id="seek"))

    raw_li = asyncio.run(li_source.search({"keywords": None, "limit": 10}))
    raw_mcf = asyncio.run(mcf_source.search({"keywords": None, "limit": 10}))
    raw_js = asyncio.run(js_source.search({"keywords": None, "limit": 10}))
    raw_seek = asyncio.run(seek_source.search({"keywords": None, "limit": 10}))

    def safe_normalize(adapter, records):
        out = []
        for r in records:
            try:
                out.append(adapter.normalize(r))
            except ValueError:
                pass
        return out

    jobs_li = safe_normalize(li_source, raw_li)
    jobs_mcf = safe_normalize(mcf_source, raw_mcf)
    jobs_js = safe_normalize(js_source, raw_js)
    jobs_seek = safe_normalize(seek_source, raw_seek)

    all_jobs = jobs_li + jobs_mcf + jobs_js + jobs_seek
    kept_jobs = []
    for j in all_jobs:
        dec = detector.check(j)
        if not dec.duplicate:
            kept_jobs.append(j)

    assert len(kept_jobs) > 0
    govtech_job = next(j for j in kept_jobs if "govtech" in j.company.lower())
    assert govtech_job.duplicate_source_count >= 2
