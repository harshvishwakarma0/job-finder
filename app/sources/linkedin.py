"""LinkedIn Jobs source adapter (PRD sections 9, 10, 14).

Owns LinkedIn-specific behavior only: URL building, browser interaction,
pagination, parsing, health checks, normalization hints. Global filter /
dedupe / validation / export stay in the pipeline.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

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
from app.sources.linkedin_parser import parse_job_detail, parse_jobs_page
from app.sources.selectors import SelectorSet, check_selector_health

logger = logging.getLogger(__name__)

SEARCH_BASE = "https://www.linkedin.com/jobs/search/"

# f_TPR codes (LinkedIn date filters)
DATE_FILTERS = {"24h": "r86400", "7d": "r604800", "30d": "r2592000", "any": None}
# f_JT codes
EMPLOYMENT_FILTERS = {"full-time": "F", "part-time": "P", "contract": "C", "temporary": "T", "internship": "I"}
# f_WT codes
WORKPLACE_FILTERS = {"on-site": "1", "remote": "2", "hybrid": "3"}


def build_search_url(
    keywords: str | list[str] | None,
    *,
    location: str | None = None,
    page: int = 0,
    date_filter: str | None = None,
    employment_type: str | None = None,
    workplace_type: str | None = None,
    geo_id: str | None = None,
) -> str:
    """Build a LinkedIn Jobs search URL with URL-safe encoding."""
    if not keywords:
        kw_str = ""
    elif isinstance(keywords, str):
        kw_str = keywords
    else:
        kw_str = " ".join(str(k) for k in keywords if k)
    query: dict[str, Any] = {"keywords": kw_str} if kw_str else {}
    if location:
        query["location"] = location
    if geo_id:
        query["geoId"] = geo_id
    if page:
        query["page"] = page
    if date_filter:
        code = DATE_FILTERS.get(str(date_filter).lower())
        if not code:
            raise ValueError(f"unknown date filter: {date_filter!r} (use 24h, 7d, 30d, any)")
        query["f_TPR"] = code
    if employment_type:
        code = EMPLOYMENT_FILTERS.get(str(employment_type).lower())
        if not code:
            raise ValueError(f"unknown employment type: {employment_type!r}")
        query["f_JT"] = code
    if workplace_type:
        code = WORKPLACE_FILTERS.get(str(workplace_type).lower())
        if not code:
            raise ValueError(f"unknown workplace type: {workplace_type!r}")
        query["f_WT"] = code
    return f"{SEARCH_BASE}?{urlencode(query)}"


class BrowserSettingsModel(BaseModel):
    headless: bool = True


class TimeoutsModel(BaseModel):
    navigation_ms: int = 30_000
    selector_ms: int = 10_000


class LinkedInSettings(BaseModel):
    location: dict[str, str] = Field(default_factory=lambda: {"country": "Singapore", "city": "Singapore"})
    keywords: list[str] = Field(default_factory=lambda: ["software engineer"])
    browser: BrowserSettingsModel = Field(default_factory=BrowserSettingsModel)
    proxy: dict[str, Any] = Field(default_factory=lambda: {"enabled": True})
    timeouts: TimeoutsModel = Field(default_factory=TimeoutsModel)
    description: dict[str, str] = Field(default_factory=lambda: {"mode": "card"})
    rate_limit: dict[str, Any] | None = None

    @property
    def location_label(self) -> str:
        return self.location.get("city") or self.location.get("country") or "Singapore"


@dataclass
class CrawlStats:
    pages: int = 0
    cards_discovered: int = 0
    new_jobs: int = 0
    duplicates: int = 0
    extraction_failures: int = 0
    stop_reason: str = ""


class LinkedInJobsSource(JobSource):
    """Playwright-driven LinkedIn guest search collector."""

    source_id = "linkedin"
    MAX_CONSECUTIVE_FAILURES = 5

    def __init__(
        self,
        settings: LinkedInSettings,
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
            locale="en-US",
            timezone_id="Asia/Singapore",
            navigation_ms=self._settings.timeouts.navigation_ms,
            selector_ms=self._settings.timeouts.selector_ms,
        )
        return BrowserFetcher(browser_settings, proxy=proxy)

    # -- JobSource interface -------------------------------------------------

    async def search(self, query_config: dict[str, Any]) -> list[dict[str, Any]]:
        """Paginate guest search for configured keywords; returns raw job dicts."""
        limit = int(query_config.get("limit") or self._max_jobs)
        raw_kw = query_config.get("keywords")
        if raw_kw is None:
            keywords = [None]
        elif isinstance(raw_kw, str):
            keywords = [raw_kw]
        else:
            keywords = raw_kw
        location = query_config.get("location") or self._settings.location_label
        date_filter = query_config.get("date_filter")
        workplace = query_config.get("workplace_type")
        employment = query_config.get("employment_type")

        stats = CrawlStats()
        records: list[dict[str, Any]] = []
        seen_keys: set[str] = set()
        fetcher = self._build_fetcher()
        consecutive_failures = 0

        try:
            for keyword in keywords:
                for page_no in range(self._max_pages):
                    if len(records) >= limit:
                        stats.stop_reason = "limit_reached"
                        break
                    url = build_search_url(
                        keyword, location=location, page=page_no,
                        date_filter=date_filter, workplace_type=workplace, employment_type=employment,
                    )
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
        """Parse jobs from an already-fetched HTML payload (context: {'html': ...})."""
        jobs, _stats = parse_jobs_page(context.get("html", ""), self._selectors)
        return jobs

    def normalize(self, raw_job: dict[str, Any]) -> Job:
        """Canonical mapping; source-specific hints only (workplace etc)."""
        job = normalize_job(raw_job, source=self.source_id)
        for key in ("workplace_type", "employment_type"):
            if raw_job.get(key):
                setattr(job, key, str(raw_job[key]).lower())
        return job

    async def health_check(self) -> bool:
        """Verify source reachability and selector health on one live page."""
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
        """Detail mode: open each job page (paced, bounded) for description etc."""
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