"""Naukri India-specific HTML parsing (PRD sections 10, 17, Stage D4B).

Pure offline parsing: fixture HTML -> raw records. The browser adapter
feeds page HTML in; the parser never touches the network.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from bs4 import BeautifulSoup, Tag

from app.sources.selectors import SelectorSet, first_match, select_chain

_WORKPLACE_RE = re.compile(r"\(([^)]*)\)")
_WORKPLACE_VALUES = {"hybrid", "on-site", "onsite", "remote", "work from home", "wfh", "field"}
_JOB_ID_RE = re.compile(r"[-/]([A-Z]{2,6}-\d+)(?:\?|$|/)", re.IGNORECASE)


@dataclass
class ParserStats:
    cards: int = 0
    skipped_empty: int = 0
    diagnostics: list[str] = field(default_factory=list)


def _workplace_from_location(location: str | None) -> str | None:
    if not location:
        return None
    loc_lower = location.lower()
    if "remote" in loc_lower or "work from home" in loc_lower or "wfh" in loc_lower:
        return "remote"
    if "hybrid" in loc_lower:
        return "hybrid"
    if "on-site" in loc_lower or "onsite" in loc_lower:
        return "on-site"
    match = _WORKPLACE_RE.search(location)
    if match and match.group(1).strip().lower() in _WORKPLACE_VALUES:
        return match.group(1).strip().lower()
    return None


def extract_naukri_job_id(card: Tag, url: str | None) -> str | None:
    """Extract source job ID from card data-job-id attr or URL pattern."""
    val = card.get("data-job-id")
    if val:
        return str(val).strip()
    if url:
        match = _JOB_ID_RE.search(url)
        if match:
            return match.group(1).upper()
    return None


def parse_jobs_page(html: str, selectors: SelectorSet) -> tuple[list[dict[str, Any]], ParserStats]:
    """Extract raw job records from a Naukri search-results page."""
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

        date_text = first_match(card, selectors["date"]) if "date" in selectors else None
        date_node = card.select_one("time")
        if not date_text and date_node:
            date_text = str(date_node.get("datetime") or date_node.get_text(" ", strip=True)).strip()

        job_id = extract_naukri_job_id(card, url)

        if not url and not title:
            stats.skipped_empty += 1
            stats.diagnostics.append(f"card #{stats.cards}: no url/title, skipped as empty")
            continue

        description = first_match(card, selectors["description"]) if "description" in selectors else None
        employment_type = first_match(card, selectors["employment_type"]) if "employment_type" in selectors else None
        workplace_type = first_match(card, selectors["workplace_type"]) if "workplace_type" in selectors else None
        salary_text = first_match(card, selectors["salary_text"]) if "salary_text" in selectors else None

        record: dict[str, Any] = {
            "source_job_id": job_id,
            "job_title": title,
            "company": company,
            "location": location,
            "description_snippet": description,
            "raw_post_date": date_text,
            "url": url or "",
            "workplace_type": workplace_type or _workplace_from_location(location),
            "employment_type": employment_type,
            "salary_text": salary_text,
        }
        records.append(record)
    return records, stats


def parse_job_detail(html: str, selectors: SelectorSet) -> dict[str, Any]:
    """Detail-mode extras: description, employment/workplace type, salary."""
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
    if "salary_text" in selectors:
        text = first_match(soup, selectors["salary_text"])
        if text:
            extras["salary_text"] = text
    return extras
