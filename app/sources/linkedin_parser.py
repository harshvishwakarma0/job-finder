"""LinkedIn-specific HTML parsing (PRD sections 10, 17).

Pure offline parsing: fixture HTML -> raw records. The browser adapter
feeds page HTML in; the parser never touches the network.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from bs4 import BeautifulSoup, Tag

from app.sources.selectors import SelectorSet, extract_job_id, first_match, select_chain

_WORKPLACE_RE = re.compile(r"\(([^)]*)\)")
_WORKPLACE_VALUES = {"hybrid", "on-site", "onsite", "remote", "in-person", "field"}


@dataclass
class ParserStats:
    cards: int = 0
    skipped_empty: int = 0
    diagnostics: list[str] = field(default_factory=list)


def _workplace_from_location(location: str | None) -> str | None:
    if not location:
        return None
    match = _WORKPLACE_RE.search(location)
    if match and match.group(1).strip().lower() in _WORKPLACE_VALUES:
        return match.group(1).strip().lower()
    return None


def parse_jobs_page(html: str, selectors: SelectorSet) -> tuple[list[dict[str, Any]], ParserStats]:
    """Extract raw job records from a LinkedIn search-results page."""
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
        title = first_match(card, selectors["title"])
        company = first_match(card, selectors["company"])
        location = first_match(card, selectors["location"])
        date_node = card.select_one("time")
        raw_post_date = str(date_node.get("datetime") or date_node.get_text(" ", strip=True)).strip() if date_node else None

        job_id = extract_job_id(card, url)

        if not url and not title:
            stats.skipped_empty += 1
            stats.diagnostics.append(f"card #{stats.cards}: no url/title, skipped as empty")
            continue

        # description in card mode comes only from visible card text
        description = first_match(card, selectors["description"]) if "description" in selectors else None

        record: dict[str, Any] = {
            "source_job_id": job_id,
            "job_title": title,
            "company": company,
            "location": location,
            "description_snippet": description,
            "raw_post_date": raw_post_date,
            "url": url or "",
            "workplace_type": _workplace_from_location(location),
        }
        # only present when extraction is meaningful; absence == None downstream
        for key in ("employment_type", "salary_text"):
            record[key] = None
        records.append(record)
    return records, stats


def parse_job_detail(html: str, selectors: SelectorSet) -> dict[str, Any]:
    """Detail-mode extras: description, employment/workplace type, salary text."""
    soup = BeautifulSoup(html or "", "html.parser")
    extras: dict[str, Any] = {}
    if "description" in selectors:
        text = first_match(soup, selectors["description"])
        if text:
            extras["description_snippet"] = text[:100_000]
    if "employment_type" in selectors:
        text = first_match(soup, selectors["employment_type"])
        if text:
            extras["employment_type"] = text
    if "workplace_type" in selectors:
        text = first_match(soup, selectors["workplace_type"])
        if text:
            extras["workplace_type"] = text
    return extras