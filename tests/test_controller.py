"""End-to-end controller test: fake fetcher + fixture HTML through the full pipeline."""
from __future__ import annotations

import asyncio
import functools
import json
from pathlib import Path

from app.core.config import RateLimitConfig, load_config
from app.pipeline.controller import run_collection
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


def test_full_pipeline_from_linkedin_fixture(tmp_path):
    config = load_config()
    source = LinkedInJobsSource(
        LinkedInSettings.model_validate(config.sources.sources["linkedin"].config),
        load_selectors("linkedin"),
        rate_limit=RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0, concurrency=1, max_retries=0, backoff_base_seconds=0.0, jitter_seconds=0.0),
        max_jobs_per_query=10,
        max_pages=1,
        fetcher=FakeFetcher(FIXTURE_HTML),
    )
    run = asyncio.run(run_collection(config, source, query={"keywords": ["software engineer"], "location": "Singapore", "limit": 10}, output_dir=str(tmp_path)))

    assert run.status in ("success", "SUCCESS")
    assert run.discovered == 8
    assert run.normalized == 7
    assert run.matched == 6
    assert run.duplicates == 0
    assert run.invalid == 1
    assert run.final_records == 6
    assert run.output_files

    records = json.loads((tmp_path / "jobs.json").read_text(encoding="utf-8"))
    assert len(records) == 6
    assert {r["source"] for r in records} == {"linkedin"}
    assert all(r["canonical_url"] == r["url"].split("?")[0].rstrip("/") or r["url"] == "" for r in records)
    assert all(r["data_quality_score"] == 1.0 for r in records)

    summary = run.render()
    assert "SUCCESS" in summary
    assert "Final records          6" in summary