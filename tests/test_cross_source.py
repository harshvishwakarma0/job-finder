"""Cross-source normalization and pipeline independence tests (Stage D2).

Proves that the core pipeline (normalization, filtering, deduplication,
validation, skills extraction, export) is source-independent and handles
LinkedIn and MyCareersFuture records identically.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.core.config import RateLimitConfig, load_config
from app.pipeline.controller import run_collection
from app.sources.linkedin import LinkedInJobsSource, LinkedInSettings
from app.sources.mycareersfuture import MyCareersFutureJobsSource, MyCareersFutureSettings
from app.sources.selectors import load_selectors
from run import SmartFakeFetcher

LINKEDIN_FIXTURE = (Path(__file__).parent / "fixtures" / "linkedin" / "jobs_page.html").read_text(encoding="utf-8")
MCF_FIXTURE = (Path(__file__).parent / "fixtures" / "mycareersfuture" / "jobs_page.html").read_text(encoding="utf-8")


def test_cross_source_schema_parity():
    config = load_config()

    # Raw LinkedIn job
    raw_li = {
        "job_title": "Senior Software Engineer",
        "company": "Tech Corp SG",
        "location": "Singapore",
        "url": "https://www.linkedin.com/jobs/view/990011",
        "description_snippet": "Full stack role requiring Python, React, and AWS.",
        "raw_post_date": "2026-08-01",
    }

    # Raw MyCareersFuture job
    raw_mcf = {
        "source_job_id": "MCF-5001",
        "job_title": "Software Engineer",
        "company": "GovTech Singapore",
        "location": "Singapore (Hybrid)",
        "url": "https://www.mycareersfuture.gov.sg/job/mcf-5001",
        "description_snippet": "GovTech is hiring a Software Engineer using Python, AWS, and Docker.",
        "raw_post_date": "Posted 2 days ago",
        "employment_type": "Full-time",
        "workplace_type": "Hybrid",
    }

    li_source = LinkedInJobsSource(
        LinkedInSettings(),
        load_selectors("linkedin"),
        rate_limit=RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0),
    )
    mcf_source = MyCareersFutureJobsSource(
        MyCareersFutureSettings(),
        load_selectors("mycareersfuture"),
        rate_limit=RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0),
    )

    job_li = li_source.normalize(raw_li)
    job_mcf = mcf_source.normalize(raw_mcf)

    # Both must be instances of canonical Job model
    assert type(job_li) is type(job_mcf)

    # Schema field keys parity
    li_dict = job_li.model_dump()
    mcf_dict = job_mcf.model_dump()
    assert li_dict.keys() == mcf_dict.keys()

    # Source tagging
    assert job_li.source == "linkedin"
    assert job_mcf.source == "mycareersfuture"

    # Both extract skills through shared extractor
    assert "Python" in job_li.skills
    assert "AWS" in job_mcf.skills


def test_cross_source_pipeline_execution(tmp_path):
    import asyncio

    async def _async_test():
        config = load_config()
        fast_rate = RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0, concurrency=1, max_retries=0)

        # 1. Run LinkedIn collection
        li_source = LinkedInJobsSource(
            LinkedInSettings(),
            load_selectors("linkedin"),
            rate_limit=fast_rate,
            max_jobs_per_query=10,
            max_pages=1,
            fetcher=SmartFakeFetcher(LINKEDIN_FIXTURE, source_id="linkedin"),
        )
        li_run = await run_collection(config, li_source, query={"keywords": None, "limit": 10}, output_dir=tmp_path / "linkedin")

        # 2. Run MyCareersFuture collection
        mcf_source = MyCareersFutureJobsSource(
            MyCareersFutureSettings(),
            load_selectors("mycareersfuture"),
            rate_limit=fast_rate,
            max_jobs_per_query=10,
            max_pages=1,
            fetcher=SmartFakeFetcher(MCF_FIXTURE, source_id="mycareersfuture"),
        )
        mcf_run = await run_collection(config, mcf_source, query={"keywords": None, "limit": 10}, output_dir=tmp_path / "mcf")

        assert li_run.status.lower() == "success"
        assert mcf_run.status.lower() == "success"

        assert li_run.final_records > 0
        assert mcf_run.final_records > 0

        # 3. Read generated artifacts and verify source tagging
        li_json = json.loads((tmp_path / "linkedin" / "jobs.json").read_text(encoding="utf-8"))
        mcf_json = json.loads((tmp_path / "mcf" / "jobs.json").read_text(encoding="utf-8"))

        assert all(j["source"] == "linkedin" for j in li_json)
        assert all(j["source"] == "mycareersfuture" for j in mcf_json)

        # 4. Verify quality scorecards exist and report 100% metrics for both
        assert li_run.quality_summary["required_completeness_pct"] == 100.0
        assert mcf_run.quality_summary["required_completeness_pct"] == 100.0

    asyncio.run(_async_test())
