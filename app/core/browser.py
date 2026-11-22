"""Reusable Playwright browser context factory (PRD sections 5, 16).

Smallest browser abstraction the project needs: one async fetcher that
returns page HTML after a navigated request. Playwright is imported lazily
so offline parser/unit tests never require the browser binary.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Protocol

from app.core.retries import RetryableError

logger = logging.getLogger(__name__)

# Content markers that indicate a blocking/interstitial page (PRD 14: behave
# like 429/403: record, slow down, retry within budget, then stop gracefully).
BLOCKING_MARKERS = ("authwall", "challenge", "captcha", "unusual traffic")


class PageFetcher(Protocol):
    async def fetch(self, url: str) -> str: ...

    async def close(self) -> None: ...


@dataclass
class BrowserSettings:
    headless: bool = True
    locale: str = "en-SG"
    timezone_id: str = "Asia/Singapore"
    viewport: dict[str, int] | None = None
    navigation_ms: int = 30_000
    selector_ms: int = 10_000


class BrowserFetcher:
    """Fetches HTML through a single Chromium page with a configurable context."""

    def __init__(self, settings: BrowserSettings, proxy: dict[str, Any] | None = None) -> None:
        self._settings = settings
        self._proxy = proxy
        self._playwright: Any = None
        self._browser: Any = None
        self._page: Any = None

    async def _ensure_page(self) -> Any:
        if self._page is not None:
            return self._page
        from playwright.async_api import async_playwright  # lazy: tests/CLI without browser

        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=self._settings.headless)
        context = await self._browser.new_context(
            locale=self._settings.locale,
            timezone_id=self._settings.timezone_id,
            viewport=self._settings.viewport or {"width": 1440, "height": 900},
            proxy=self._proxy,
        )
        self._page = await context.new_page()
        return self._page

    async def fetch(self, url: str) -> str:
        page = await self._ensure_page()
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=self._settings.navigation_ms)
            if "authwall" in page.url.lower() or "captcha" in page.url.lower() or "challenge" in page.url.lower():
                raise RetryableError("blocking page marker: captcha")
            html = await page.content()
        except RetryableError:
            raise
        except Exception as exc:  # playwright.TimeoutError et al.
            current_url = getattr(page, "url", "").lower()
            if "authwall" in current_url or "captcha" in current_url or "navigating" in str(exc).lower():
                raise RetryableError("blocking page marker: captcha") from exc
            raise RetryableError(f"navigation failed: {type(exc).__name__}") from exc

        lowered = html.lower()
        for marker in BLOCKING_MARKERS:
            if marker in lowered:
                raise RetryableError(f"blocking page marker: {marker}")
        return html

    async def close(self) -> None:
        if self._browser is not None:
            await self._browser.close()
        if self._playwright is not None:
            await self._playwright.stop()
        self._browser = self._page = self._playwright = None