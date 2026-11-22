"""Cross-source deduplication, provenance retention, and distinct opening preservation tests (Stage D3)."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

from app.core.config import RateLimitConfig, load_config
from app.models.job import Job
from app.pipeline.controller import run_collection
from app.pipeline.dedupe import DuplicateDetector
from app.sources.jobstreet import JobStreetJobsSource, JobStreetSettings
from app.sources.linkedin import LinkedInJobsSource, LinkedInSettings
from app.sources.mycareersfuture import MyCareersFutureJobsSource, MyCareersFutureSettings
from app.sources.selectors import load_selectors
from run import SmartFakeFetcher

LINKEDIN_FIXTURE = (Path(__file__).parent / "fixtures" / "linkedin" / "jobs_page.html").read_text(encoding="utf-8")
MCF_FIXTURE = (Path(__file__).parent / "fixtures" / "mycareersfuture" / "jobs_page.html").read_text(encoding="utf-8")
JOBSTREET_FIXTURE = (Path(__file__).parent / "fixtures" / "jobstreet" / "jobs_page.html").read_text(encoding="utf-8")


def test_exact_canonical_url_duplicate():
    detector = DuplicateDetector()
    j1 = Job(source="linkedin", job_title="Software Engineer", company="GovTech", location="Singapore", url="https://www.linkedin.com/jobs/view/1001?ref=abc")
    j2 = Job(source="linkedin", job_title="Software Engineer", company="GovTech", location="Singapore", url="https://www.linkedin.com/jobs/view/1001?ref=xyz#fragment")

    d1 = detector.check(j1)
    d2 = detector.check(j2)

    assert d1.duplicate is False
    assert d2.duplicate is True
    assert d2.reason == "duplicate_url"


def test_same_source_job_id_duplicate():
    detector = DuplicateDetector()
    j1 = Job(source="mycareersfuture", source_job_id="MCF-5001", job_title="Software Engineer", company="GovTech", location="Singapore", url="https://www.mcf.gov.sg/job/1")
    j2 = Job(source="mycareersfuture", source_job_id="MCF-5001", job_title="Software Engineer", company="GovTech Singapore", location="Singapore", url="https://www.mcf.gov.sg/job/1-alt")

    d1 = detector.check(j1)
    d2 = detector.check(j2)

    assert d1.duplicate is False
    assert d2.duplicate is True
    assert d2.reason == "duplicate_source_id"


def test_strong_cross_source_text_similarity_duplicate():
    detector = DuplicateDetector()
    j1 = Job(
        source="linkedin",
        source_job_id="LI-9001",
        job_title="Software Engineer",
        company="GovTech Singapore",
        location="Singapore",
        description_snippet="Python, AWS, and Docker microservices.",
        url="https://www.linkedin.com/jobs/view/9001",
        skills=["Python", "AWS"],
    )
    j2 = Job(
        source="jobstreet",
        source_job_id="JS-9001",
        job_title="Software Engineer",
        company="GovTech Singapore Pte Ltd",
        location="Singapore",
        description_snippet="Python, AWS, Docker and React microservices.",
        url="https://www.jobstreet.com.sg/job/js-9001",
        skills=["Docker", "React"],
    )

    d1 = detector.check(j1)
    d2 = detector.check(j2)

    assert d1.duplicate is False
    assert d2.duplicate is True
    assert d2.reason in ("duplicate_similarity", "duplicate_fingerprint")

    # Provenance retention check
    assert j1.duplicate_source_count == 2
    assert "linkedin" in j1.sources
    assert "jobstreet" in j1.sources
    assert len(j1.source_urls) == 2
    assert "React" in j1.skills
    assert "Python" in j1.skills


def test_similar_but_distinct_jobs_preserved():
    detector = DuplicateDetector()
    j1 = Job(source="jobstreet", source_job_id="JS-9003", job_title="Frontend Developer", company="Grab Singapore", location="Singapore", url="https://www.jobstreet.com.sg/job/js-9003")
    j2 = Job(source="jobstreet", source_job_id="JS-9005", job_title="Data Engineer", company="Grab Singapore", location="Singapore", url="https://www.jobstreet.com.sg/job/js-9005")

    d1 = detector.check(j1)
    d2 = detector.check(j2)

    assert d1.duplicate is False
    assert d2.duplicate is False  # Kept distinct because JS-9003 != JS-9005 within same source!


def test_three_source_duplicate_provenance_retention(tmp_path):
    def _run():
        config = load_config()
        fast_rate = RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0, concurrency=1, max_retries=0)

        detector = DuplicateDetector()
        li_source = LinkedInJobsSource(LinkedInSettings(), load_selectors("linkedin"), rate_limit=fast_rate, max_jobs_per_query=10, fetcher=SmartFakeFetcher(LINKEDIN_FIXTURE, source_id="linkedin"))
        mcf_source = MyCareersFutureJobsSource(MyCareersFutureSettings(), load_selectors("mycareersfuture"), rate_limit=fast_rate, max_jobs_per_query=10, fetcher=SmartFakeFetcher(MCF_FIXTURE, source_id="mycareersfuture"))
        js_source = JobStreetJobsSource(JobStreetSettings(), load_selectors("jobstreet"), rate_limit=fast_rate, max_jobs_per_query=10, fetcher=SmartFakeFetcher(JOBSTREET_FIXTURE, source_id="jobstreet"))

        raw_li = asyncio.run(li_source.search({"keywords": None, "limit": 10}))
        raw_mcf = asyncio.run(mcf_source.search({"keywords": None, "limit": 10}))
        raw_js = asyncio.run(js_source.search({"keywords": None, "limit": 10}))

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

        all_candidate_jobs = jobs_li + jobs_mcf + jobs_js
        kept_jobs = []
        for j in all_candidate_jobs:
            dec = detector.check(j)
            if not dec.duplicate:
                kept_jobs.append(j)

        govtech_job = next(j for j in kept_jobs if "govtech" in j.company.lower())
        assert govtech_job.duplicate_source_count >= 2
        assert "linkedin" in govtech_job.sources or "mycareersfuture" in govtech_job.sources or "jobstreet" in govtech_job.sources
        assert len(govtech_job.source_urls) >= 2

    _run()
