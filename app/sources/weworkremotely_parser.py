"""We Work Remotely-specific HTML parsing (Stage D4C).

Pure offline parsing: fixture HTML -> raw records. The browser adapter
feeds page HTML in; the parser never touches the network.

Listing pages: <li class="feature"> (featured) / <li class="new"> (regular),
each with a job link, company, title, location ("Remote - United States",
"Anywhere in the World", ...) and relative time.

Detail pages: description in .job_description; the sidebar renders
<label, value> pairs as <div class="job_detail"><span>...</span>...</div>.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from app.sources.selectors import SelectorSet, first_match, select_chain

_JOB_LINK_RE = re.compile(r"/remote-jobs/[^/]+/[^/?#]+")
_SLUG_RE = re.compile(r"/remote-jobs/[^/]+/([^/?#]+)")

# Real WWR listing anchors are relative ("/remote-jobs/<company>/<slug>").
WWR_BASE = "https://weworkremotely.com"

# Detail sidebar labels -> canonical field names.
_DETAIL_LABELS: dict[str, re.Pattern[str]] = {
    "employment_type": re.compile(r"job\s*type", re.IGNORECASE),
    "salary_text": re.compile(r"compensation", re.IGNORECASE),
}


@dataclass
class ParserStats:
    cards: int = 0
    skipped_empty: int = 0
    diagnostics: list[str] = field(default_factory=list)


def _workplace_from_location(location: str | None) -> str | None:
    if location and "remote" in location.lower():
        return "remote"
    return None


def extract_wwr_job_id(card: Tag, url: str | None) -> str | None:
    """Source job ID from card data attributes, else from the URL slug."""
    for attr in ("data-job-id", "data-job-slug"):
        val = card.get(attr)
        if val:
            return str(val).strip()
    if url:
        match = _SLUG_RE.search(url)
        if match:
            return match.group(1)
    return None


def parse_jobs_page(html: str, selectors: SelectorSet) -> tuple[list[dict[str, Any]], ParserStats]:
    """Extract raw job records from a WWR category listing page."""
    soup = BeautifulSoup(html or "", "html.parser")
    stats = ParserStats()
    cards = select_chain(soup, selectors["job_card"])
    if not cards:
        stats.diagnostics.append("no job cards matched")
        return [], stats

    records: list[dict[str, Any]] = []
    for card in cards:
        stats.cards += 1
        url = first_match(card, selectors["url"], attribute="href")
        if url and url.startswith("/"):
            url = urljoin(WWR_BASE, url)
        title = first_match(card, selectors["title"])
        company = first_match(card, selectors["company"])
        location = first_match(card, selectors["location"])

        date_text = first_match(card, selectors["date"]) if "date" in selectors else None
        date_node = card.select_one("time")
        if not date_text and date_node:
            date_text = str(date_node.get("datetime") or date_node.get_text(" ", strip=True)).strip()

        job_id = extract_wwr_job_id(card, url)

        if not url and not title:
            stats.skipped_empty += 1
            stats.diagnostics.append(f"card #{stats.cards}: no url/title, skipped as empty")
            continue

        description = first_match(card, selectors["description"]) if "description" in selectors else None

        record: dict[str, Any] = {
            "source_job_id": job_id,
            "job_title": title,
            "company": company,
            "location": location,
            "description_snippet": description,
            "raw_post_date": date_text,
            "url": url or "",
            "workplace_type": _workplace_from_location(location),
        }
        # WWR listing cards do not expose these; absence == None downstream.
        for key in ("employment_type", "salary_text"):
            record[key] = None
        records.append(record)
    return records, stats


def _detail_label_value(soup: BeautifulSoup, label_re: re.Pattern[str]) -> str | None:
    """Value of the first sidebar row whose first span matches the label."""
    for row in soup.select("div.job_detail"):
        spans = row.find_all("span")
        if len(spans) >= 2 and label_re.search(spans[0].get_text(" ", strip=True) or ""):
            value = spans[-1].get_text(" ", strip=True)
            if value:
                return value
    return None


def parse_job_detail(html: str, selectors: SelectorSet) -> dict[str, Any]:
    """Detail-mode extras: description, employment type, compensation."""
    soup = BeautifulSoup(html or "", "html.parser")
    extras: dict[str, Any] = {}
    if "description" in selectors:
        text = first_match(soup, selectors["description"])
        if text:
            extras["description_snippet"] = text[:100_000]
    # Sidebar fields are matched by their label row, never by a bare chain
    # match: a plain `div.job_detail` grab would capture "Category" rows.
    for key, label_re in _DETAIL_LABELS.items():
        value = _detail_label_value(soup, label_re)
        if value:
            extras[key] = value
    return extras
