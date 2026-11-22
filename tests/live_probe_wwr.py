"""Tiny live probe of We Work Remotely (Stage D4C, optional evidence).

Fetches ONE category page with the production browser fetcher, parses it,
and checks selector health. No pagination, small limit, normal pacing.
Run with the venv interpreter (has playwright):
    .venv\\Scripts\\python.exe tests/live_probe_wwr.py
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.browser import BrowserFetcher, BrowserSettings  # noqa: E402
from app.core.proxy import proxy_config  # noqa: E402
from app.sources.selectors import check_selector_health, load_selectors  # noqa: E402
from app.sources.weworkremotely import build_category_url  # noqa: E402
from app.sources.weworkremotely_parser import parse_jobs_page  # noqa: E402


async def main() -> int:
    selectors = load_selectors("weworkremotely")
    fetcher = BrowserFetcher(
        BrowserSettings(headless=True, navigation_ms=45_000, selector_ms=15_000),
        proxy=proxy_config(enabled_in_config=False),
    )
    url = build_category_url("remote-programming-jobs")
    try:
        html = await fetcher.fetch(url)
    except Exception as exc:  # pragma: no cover - live path
        print(f"LIVE PROBE BLOCKED: {type(exc).__name__}: {exc}")
        return 2
    finally:
        await fetcher.close()

    records, stats = parse_jobs_page(html, selectors)
    report = check_selector_health(html, selectors)

    print(f"fetched={url}")
    print(f"cards={stats.cards} parsed={len(records)} health={report.healthy}/{len(report.fields)}")
    for r in records[:3]:
        print(f"  {r.get('job_title')} | {r.get('company')} | {r.get('location')} | {r.get('url')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))