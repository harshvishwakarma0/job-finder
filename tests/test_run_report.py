"""Tests for Stage C.7 run report, evidence layer, status classification, and quality scorecard."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from app.core.config import RateLimitConfig, load_config
from app.models.job import Job
from app.models.run import RunRecord
from app.pipeline.controller import run_collection
from app.pipeline.export import export_manifest
from app.pipeline.validate import calculate_quality_metrics
from app.sources.linkedin import LinkedInJobsSource, LinkedInSettings
from app.sources.selectors import load_selectors

FIXTURE = Path(__file__).parent / "fixtures" / "linkedin" / "jobs_page.html"
FIXTURE_HTML = FIXTURE.read_text(encoding="utf-8")


class FakeFetcher:
    def __init__(self, html: str):
        self._html = html

    async def fetch(self, url: str) -> str:
        return self._html

    async def close(self) -> None:
        pass


class BlockingFetcher:
    async def fetch(self, url: str) -> str:
        raise Exception("blocking page marker: captcha")

    async def close(self) -> None:
        pass


def test_run_status_success_and_manifest(tmp_path):
    config = load_config()
    source = LinkedInJobsSource(
        LinkedInSettings.model_validate(config.sources.sources["linkedin"].config),
        load_selectors("linkedin"),
        rate_limit=RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0, concurrency=1, max_retries=0),
        max_jobs_per_query=10,
        max_pages=1,
        fetcher=FakeFetcher(FIXTURE_HTML),
    )

    run = asyncio.run(
        run_collection(
            config,
            source,
            query={"keywords": None, "location": "Singapore", "limit": 10},
            output_dir=str(tmp_path),
            execution_mode="fixture",
        )
    )

    assert run.status.lower() == "success"
    assert run.execution_mode == "fixture"
    assert (tmp_path / "run_manifest.json").exists()

    manifest = json.loads((tmp_path / "run_manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"].lower() == "success"
    assert manifest["execution_mode"] == "fixture"
    assert manifest["source"] == "linkedin"
    assert manifest["final_records"] > 0

    rendered = run.render()
    assert "Status                 SUCCESS" in rendered
    assert "Execution Mode         FIXTURE" in rendered


def test_run_status_blocked_on_captcha(tmp_path):
    config = load_config()
    source = LinkedInJobsSource(
        LinkedInSettings.model_validate(config.sources.sources["linkedin"].config),
        load_selectors("linkedin"),
        rate_limit=RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0, concurrency=1, max_retries=0),
        max_jobs_per_query=10,
        max_pages=1,
        fetcher=BlockingFetcher(),
    )

    run = asyncio.run(
        run_collection(
            config,
            source,
            query={"keywords": None, "location": "Singapore", "limit": 10},
            output_dir=str(tmp_path),
            execution_mode="live",
        )
    )

    assert run.status.lower() == "blocked"
    assert run.execution_mode == "live"
    assert run.blocking_events > 0
    assert "authwall/CAPTCHA" in run.failure_reason

    rendered = run.render()
    assert "Status                 BLOCKED" in rendered
    assert "No fabricated records were generated." in rendered


def test_quality_scorecard_calculation():
    job1 = Job(
        job_id="linkedin:1",
        source="linkedin",
        job_title="Software Engineer",
        company="Acme",
        location="Singapore",
        url="https://www.linkedin.com/jobs/view/1",
        data_quality_score=1.0,
        post_date="2026-08-10",
        description_snippet="Full description here.",
    )
    job2 = Job(
        job_id="linkedin:2",
        source="linkedin",
        job_title="Backend Developer",
        company="Beta",
        location="Singapore",
        url="https://www.linkedin.com/jobs/view/2",
        data_quality_score=1.0,
        post_date="2026-08-11",
        description_snippet="Another description.",
    )

    qs = calculate_quality_metrics([job1, job2])
    assert qs["total_records"] == 2
    assert qs["required_completeness_pct"] == 100.0
    assert qs["valid_urls_pct"] == 100.0
    assert qs["valid_dates_pct"] == 100.0
    assert qs["descriptions_pct"] == 100.0
    assert qs["avg_quality_score"] == 1.0


def test_job_execution_mode_provenance():
    job_live = Job(source="linkedin", job_title="Engineer", company="Co", location="SG", url="https://x.io/1", execution_mode="live")
    job_fix = Job(source="linkedin", job_title="Engineer", company="Co", location="SG", url="https://x.io/2", execution_mode="fixture")
    assert job_live.execution_mode == "live"
    assert job_fix.execution_mode == "fixture"
