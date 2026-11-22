"""We Work Remotely source adapter (Stage D4C, PRD sections 9, 10, 14).

Single flagship U.S. remote source. Owns WWR-specific behavior only: URL
building, browser interaction, category crawling, parsing, health checks,
normalization hints (remote_scope eligibility). Global filter / dedupe /
validation / export stay in the pipeline.

WWR has no verified server-side country filter, so we crawl the configured
category pages and let the global location filter decide which jobs pass.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, Field

from app.core.browser import BrowserFetcher, BrowserSettings, PageFetcher
from app.core.config import RateLimitConfig
from app.core.proxy import proxy_config
from app.core.rate_limit import RateLimiter
from app.core.retries import NonRetryableError, RetryableError, with_bounded_retries
from app.models.job import Job
from app.pipeline.dedupe import canonicalize_url
from app.pipeline.normalize import normalize_job
from app.sources.base import JobSource
from app.sources.selectors import SelectorSet, check_selector_health
from app.sources.weworkremotely_parser import parse_job_detail, parse_jobs_page

logger = logging.getLogger(__name__)

WWR_BASE = "https://weworkremotely.com"


def build_category_url(slug: str) -> str:
    """Category listing URL (no verified ?page= parameter exists)."""
    slug = (slug or "").strip().strip("/")
    if not slug:
        raise ValueError("weworkremotely category slug is required")
    return f"{WWR_BASE}/categories/{slug}"


class BrowserSettingsModel(BaseModel):
    headless: bool = True


class TimeoutsModel(BaseModel):
    navigation_ms: int = 30_000
    selector_ms: int = 10_000


class PaginationModel(BaseModel):
    enabled: bool = False  # WWR page param is unverified; never assume ?page=N


class WWRSettings(BaseModel):
    location: dict[str, str] = Field(default_factory=lambda: {"country": "United States"})
    categories: dict[str, list[str]] = Field(
        default_factory=lambda: {
            "technology": [
                "remote-programming-jobs",
                "remote-devops-sysadmin-jobs",
                "remote-data-jobs",
            ]
        }
    )
    browser: BrowserSettingsModel = Field(default_factory=BrowserSettingsModel)
    proxy: dict[str, Any] = Field(default_factory=lambda: {"enabled": False})
    timeouts: TimeoutsModel = Field(default_factory=TimeoutsModel)
    description: dict[str, str] = Field(default_factory=lambda: {"mode": "detail"})
    pagination: PaginationModel = Field(default_factory=PaginationModel)
    rate_limit: dict[str, Any] | None = None

    @property
    def location_label(self) -> str:
        return self.location.get("country") or "United States"

    def category_slugs(self) -> list[str]:
        return [slug for slugs in self.categories.values() for slug in slugs]


@dataclass
class CrawlStats:
    pages: int = 0
    cards_discovered: int = 0
    new_jobs: int = 0
    duplicates: int = 0
    extraction_failures: int = 0
    stop_reason: str = ""


class WWRJobsSource(JobSource):
    """Browser-driven We Work Remotely category crawler (U.S. remote)."""

    source_id = "weworkremotely"
    MAX_CONSECUTIVE_FAILURES = 5

    def __init__(
        self,
        settings: WWRSettings,
        selectors: SelectorSet,
        *,
        rate_limit: RateLimitConfig,
        max_jobs_per_query: int = 100,
        max_pages: int = 1,
        fetcher: PageFetcher | None = None,
    ) -> None:
        self._settings = settings
        self._selectors = selectors
        self._max_jobs = max_jobs_per_query
        self._max_pages = max_pages
        if settings.rate_limit:
            rate_limit = RateLimitConfig.model_validate(settings.rate_limit)
        self._rate_limiter = RateLimiter(rate_limit)
        self._retry_config = rate_limit
        self._fetcher = fetcher

    def _build_fetcher(self) -> PageFetcher:
        if self._fetcher is not None:
            return self._fetcher
        proxy = proxy_config(enabled_in_config=bool(self._settings.proxy.get("enabled")))
        browser_settings = BrowserSettings(
            headless=self._settings.browser.headless,
            locale="en-US",
            timezone_id="America/New_York",
            navigation_ms=self._settings.timeouts.navigation_ms,
            selector_ms=self._settings.timeouts.selector_ms,
        )
        return BrowserFetcher(browser_settings, proxy=proxy)

    # -- JobSource interface -------------------------------------------------

    async def search(self, query_config: dict[str, Any]) -> list[dict[str, Any]]:
        """Crawl configured WWR category pages; returns raw job records."""
        limit = int(query_config.get("limit") or self._max_jobs)
        stats = CrawlStats()
        records: list[dict[str, Any]] = []
        seen_keys: set[str] = set()
        fetcher = self._build_fetcher()
        consecutive_failures = 0

        try:
            for slug in self._settings.category_slugs():
                if len(records) >= limit:
                    stats.stop_reason = "limit_reached"
                    break
                url = build_category_url(slug)
                logger.info("page_loading", {"source": self.source_id, "url": url, "category": slug})
                try:
                    await self._rate_limiter.wait()
                    html = await with_bounded_retries(
                        lambda: fetcher.fetch(url),
                        config=self._retry_config,
                        logger=logger,
                        source=self.source_id,
                    )
                except (RetryableError, NonRetryableError) as exc:
                    consecutive_failures += 1
                    last_err_msg = str(exc)
                    logger.warning("source_error", {"reason": str(exc), "source": self.source_id})
                    if consecutive_failures >= self.MAX_CONSECUTIVE_FAILURES:
                        stats.stop_reason = "error_threshold_reached"
                        if not records:
                            raise RetryableError(f"crawl blocked: {last_err_msg}") from exc
                        break
                    continue

                consecutive_failures = 0
                stats.pages += 1
                jobs, parse_stats = parse_jobs_page(html, self._selectors)
                stats.cards_discovered += parse_stats.cards
                stats.extraction_failures += parse_stats.skipped_empty
                new = 0
                for job in jobs:
                    if job.get("url"):
                        key = f"url:{canonicalize_url(job['url'])}"
                    elif job.get("source_job_id"):
                        key = f"id:{job['source_job_id']}"
                    else:
                        key = f"raw:{job.get('job_title')}|{job.get('company')}"

                    if key in seen_keys:
                        stats.duplicates += 1
                        continue
                    seen_keys.add(key)
                    records.append(job)
                    new += 1
                    if len(records) >= limit:
                        break

                stats.new_jobs = len(records)
                logger.info(
                    "page_loaded",
                    {"cards": parse_stats.cards, "new": new, "duplicates": len(jobs) - new, "source": self.source_id},
                )
                if new == 0:
                    stats.stop_reason = "category_exhausted"
                    break
            if stats.stop_reason in ("limit_reached", "error_threshold_reached"):
                pass

            if self._settings.description.get("mode") == "detail" and records:
                records = await self._enrich_details(records, fetcher, limit)
        finally:
            await fetcher.close()

        logger.info(
            "crawl_done",
            {
                "source": self.source_id,
                "pages": stats.pages,
                "discovered": stats.cards_discovered,
                "new_jobs": stats.new_jobs,
                "duplicates": stats.duplicates,
                "extraction_failures": stats.extraction_failures,
                "stop_reason": stats.stop_reason or "query_exhausted",
            },
        )
        return records

    async def extract(self, context: dict[str, Any]) -> list[dict[str, Any]]:
        """Parse jobs from an already-fetched HTML payload."""
        jobs, _stats = parse_jobs_page(context.get("html", ""), self._selectors)
        return jobs

    def normalize(self, raw_job: dict[str, Any]) -> Job:
        """Canonical mapping using the shared normalization layer."""
        job = normalize_job(raw_job, source=self.source_id)
        for key in ("workplace_type", "employment_type"):
            if raw_job.get(key):
                setattr(job, key, str(raw_job[key]).lower())
        return job

    async def health_check(self) -> bool:
        """Verify source reachability and selector health."""
        url = build_category_url(self._settings.category_slugs()[0])
        fetcher = self._build_fetcher()
        try:
            await self._rate_limiter.wait()
            html = await fetcher.fetch(url)
            report = check_selector_health(html, self._selectors)
            return report.healthy == len(report.fields)
        except (RetryableError, NonRetryableError):
            return False
        finally:
            await fetcher.close()

    async def _enrich_details(self, records: list[dict[str, Any]], fetcher: PageFetcher, limit: int) -> list[dict[str, Any]]:
        """Detail mode: open each job detail page for description & extra fields."""
        enriched: list[dict[str, Any]] = []
        for idx, record in enumerate(records):
            if idx >= limit or not record.get("url"):
                enriched.append(record)
                continue
            logger.info("detail_fetch", {"url": record["url"], "source": self.source_id})
            try:
                await self._rate_limiter.wait()
                html = await with_bounded_retries(
                    lambda: fetcher.fetch(record["url"]),
                    config=self._retry_config,
                    logger=logger,
                    source=self.source_id,
                )
                record = {**record, **parse_job_detail(html, self._selectors)}
            except (RetryableError, NonRetryableError) as exc:
                logger.warning("detail_failed", {"reason": str(exc), "source": self.source_id})
            enriched.append(record)
        return enriched