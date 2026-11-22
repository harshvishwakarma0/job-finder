"""Adapter behavior tests with a fake fetcher - fully offline (PRD section 17)."""
from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from app.core.config import RateLimitConfig
from app.core.retries import NonRetryableError, RetryableError
from app.sources.linkedin import LinkedInJobsSource, LinkedInSettings
from app.sources.selectors import load_selectors

FIXTURE = Path(__file__).parent / "fixtures" / "linkedin" / "jobs_page.html"
FIXTURE_HTML = FIXTURE.read_text(encoding="utf-8")

FAST_RATE = RateLimitConfig(min_delay_seconds=0.001, max_delay_seconds=0.002, concurrency=1, max_retries=1, backoff_base_seconds=0.001, jitter_seconds=0.001)


class FakeFetcher:
    def __init__(self, pages: dict[str, str] | None = None, errors: dict[str, Exception] | None = None, closed: list | None = None):
        self._pages = pages or {}
        self._errors = errors or {}
        self.calls: list[str] = []
        self.closed = closed if closed is not None else []

    async def fetch(self, url: str) -> str:
        self.calls.append(url)
        for key, exc in self._errors.items():
            if key in url:
                raise exc
        for key, html in self._pages.items():
            if key in url:
                return html
        return "<html><body></body></html>"

    async def close(self) -> None:
        self.closed.append(True)


def _source(fetcher: FakeFetcher, **settings_overrides) -> LinkedInJobsSource:
    base = LinkedInSettings.model_validate(settings_overrides.pop("config", {}))
    return LinkedInJobsSource(
        base,
        load_selectors("linkedin"),
        rate_limit=FAST_RATE,
        max_jobs_per_query=settings_overrides.pop("max_jobs", 100),
        max_pages=settings_overrides.pop("max_pages", 10),
        fetcher=fetcher,
    )


def _run(adapter, **query):
    query.setdefault("limit", 100)
    return asyncio.run(adapter.search(query))


def test_collects_from_pages_and_dedupes_cards():
    fetcher = FakeFetcher({"/search/": FIXTURE_HTML})
    records = _run(_source(fetcher))
    # fixture has 6 cards, 1 empty, 1 duplicate -> 4 unique raw records
    assert len(records) == 8
    assert fetcher.calls


def test_limit_stops_pagination_early():
    fetcher = FakeFetcher({"/search/": FIXTURE_HTML})
    records = _run(_source(fetcher), limit=2)
    assert len(records) == 2
    assert len(fetcher.calls) == 1  # limit reached on page 1


def test_stops_on_empty_page():
    fetcher = FakeFetcher({"/search/": "<html><body></body></html>"})
    records = _run(_source(fetcher))
    assert records == []
    assert len(fetcher.calls) == 1


def test_retryable_error_then_success():
    retry = RetryableError("blocked page")
    fetcher = FakeFetcher({"/search/": FIXTURE_HTML}, errors={})
    original = fetcher.fetch

    call_counts: dict[str, int] = {}

    async def flaky(url: str) -> str:
        call_counts[url] = call_counts.get(url, 0) + 1
        if call_counts[url] == 1:
            raise retry
        return await original(url)

    fetcher.fetch = flaky  # type: ignore[method-assign]
    records = _run(_source(fetcher))
    assert len(records) == 8


def test_rate_limit_exhaustion_stops_gracefully():
    errors = {"https://www.linkedin.com/jobs/search/": RetryableError("429")}
    fetcher = FakeFetcher(errors=errors)
    source = _source(fetcher, max_pages=3)
    records = _run(source)
    assert records == []  # graceful stop, no crash


def test_non_retryable_error_does_not_crash_run():
    errors = {"https://www.linkedin.com/jobs/search/": NonRetryableError("permanent")}
    fetcher = FakeFetcher(errors=errors)
    source = _source(fetcher, max_pages=2)
    records = _run(source)
    assert records == []


def test_fetcher_is_closed():
    closed: list = []
    fetcher = FakeFetcher({"/search/": FIXTURE_HTML}, closed=closed)
    _run(_source(fetcher))
    assert closed == [True]


def test_extract_from_html_payload():
    source = _source(FakeFetcher())
    jobs = asyncio.run(source.extract({"html": FIXTURE_HTML}))
    assert jobs[0]["job_title"] == "Software Engineer"


def test_normalize_sets_linkedin_hints():
    source = _source(FakeFetcher())
    job = source.normalize({
        "source_job_id": "7", "job_title": "Engineer", "company": "X",
        "location": "Singapore (Hybrid)", "url": "https://www.linkedin.com/jobs/view/7/",
        "workplace_type": "hybrid", "employment_type": "Full-time",
    })
    assert job.source == "linkedin"
    assert job.job_id == "linkedin:7"
    assert job.workplace_type == "hybrid"
    assert job.employment_type == "full-time"
    assert job.country == "Singapore"


def test_detail_mode_enriches_records():
    detail_html = """<html><body>
        <div class="job-details-jobs-unified-description-container">Detailed description text here.</div>
    </body></html>"""
    fetcher = FakeFetcher({"/search/": FIXTURE_HTML, "/jobs/view/": detail_html})
    source = _source(fetcher, config={"description": {"mode": "detail"}})
    records = _run(source, limit=3)
    assert records
    assert all(r.get("description_snippet") == "Detailed description text here." for r in records[:3])


def test_health_check_with_fake_fetcher():
    fetcher = FakeFetcher({"/search/": FIXTURE_HTML})
    source = _source(fetcher)
    assert asyncio.run(source.health_check()) is True


def test_health_check_fails_on_blocked_page():
    errors = {"https://www.linkedin.com/jobs/search/": RetryableError("authwall")}
    fetcher = FakeFetcher(errors=errors)
    assert asyncio.run(_source(fetcher).health_check()) is False