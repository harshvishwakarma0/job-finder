"""Naukri India source adapter (PRD sections 9, 10, 14, Stage D4B).

Owns Naukri-specific behavior only: URL building, browser interaction,
pagination, parsing, health checks, normalization hints. Global filter /
dedupe / validation / export stay in the pipeline.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote_plus, urlencode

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
from app.sources.naukri_parser import parse_job_detail, parse_jobs_page
from app.sources.selectors import SelectorSet, check_selector_health

logger = logging.getLogger(__name__)

NAUKRI_SEARCH_BASE = "https://www.naukri.com"


def build_search_url(
    keywords: str | list[str] | None,
    *,
    location: str | None = None,
    page: int = 0,
) -> str:
    """Build a Naukri search URL.

    Naukri uses path-encoded location slug and query params for keyword + page.
    Example: https://www.naukri.com/software-engineer-jobs-in-bengaluru?k=python&pg=2
    """
    if not keywords:
        kw_str = ""
    elif isinstance(keywords, str):
        kw_str = keywords
    else:
        kw_str = " ".join(str(k) for k in keywords if k)

    loc_slug = location.lower().replace(" ", "-") if location else "india"
    title_slug = kw_str.lower().replace(" ", "-") + "-jobs-in-" + loc_slug if kw_str else f"it-jobs-in-{loc_slug}"
    params: dict[str, Any] = {}
    if kw_str:
        params["k"] = kw_str
    if page > 1:
        params["pg"] = page
    query_str = f"?{urlencode(params)}" if params else ""
    return f"{NAUKRI_SEARCH_BASE}/{title_slug}{query_str}"


class BrowserSettingsModel(BaseModel):
    headless: bool = True


class TimeoutsModel(BaseModel):
    navigation_ms: int = 30_000
    selector_ms: int = 10_000


class NaukriSettings(BaseModel):
    location: dict[str, str] = Field(default_factory=lambda: {"country": "India", "city": "Bengaluru"})
    keywords: list[str] = Field(default_factory=lambda: ["software engineer"])
    browser: BrowserSettingsModel = Field(default_factory=BrowserSettingsModel)
    proxy: dict[str, Any] = Field(default_factory=lambda: {"enabled": False})
    timeouts: TimeoutsModel = Field(default_factory=TimeoutsModel)
    description: dict[str, str] = Field(default_factory=lambda: {"mode": "card"})
    rate_limit: dict[str, Any] | None = None

    @property
    def location_label(self) -> str:
        return self.location.get("city") or self.location.get("country") or "India"


@dataclass
class CrawlStats:
    pages: int = 0
    cards_discovered: int = 0
    new_jobs: int = 0
    duplicates: int = 0
    extraction_failures: int = 0
    stop_reason: str = ""


class NaukriJobsSource(JobSource):
    """Playwright-driven Naukri India collector with bounded pagination."""

    source_id = "naukri"
    MAX_CONSECUTIVE_FAILURES = 5

    def __init__(
        self,
        settings: NaukriSettings,
        selectors: SelectorSet,
        *,
        rate_limit: RateLimitConfig,
        max_jobs_per_query: int = 100,
        max_pages: int = 10,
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
            locale="en-IN",
            timezone_id="Asia/Kolkata",
            navigation_ms=self._settings.timeouts.navigation_ms,
            selector_ms=self._settings.timeouts.selector_ms,
        )
        return BrowserFetcher(browser_settings, proxy=proxy)

    # -- JobSource interface -------------------------------------------------

    async def search(self, query_config: dict[str, Any]) -> list[dict[str, Any]]:
        """Paginate configured keyword queries; returns raw job records."""
        limit = int(query_config.get("limit") or self._max_jobs)
        raw_kw = query_config.get("keywords")
        if raw_kw is None:
            keywords = [None]
        elif isinstance(raw_kw, str):
            keywords = [raw_kw]
        else:
            keywords = raw_kw

        stats = CrawlStats()
        records: list[dict[str, Any]] = []
        seen_keys: set[str] = set()
        fetcher = self._build_fetcher()
        consecutive_failures = 0

        try:
            for keyword in keywords:
                for page_no in range(1, self._max_pages + 1):
                    if len(records) >= limit:
                        stats.stop_reason = "limit_reached"
                        break
                    url = build_search_url(keyword, location=self._settings.location_label, page=page_no)
                    logger.info("page_loading", {"page": page_no, "keyword": keyword, "source": self.source_id, "url": url})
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
                        {"page": page_no, "cards": parse_stats.cards, "new": new, "duplicates": len(jobs) - new, "source": self.source_id},
                    )
                    if new == 0:
                        break
                if stats.stop_reason in ("limit_reached", "error_threshold_reached"):
                    break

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
        url = build_search_url(self._settings.keywords[0], location=self._settings.location_label)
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
