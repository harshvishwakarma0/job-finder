"""Normalization helpers + raw->Job entry point (PRD sections 8, 9).

Shared, source-agnostic cleaning. Adapters map their raw fields and call
these helpers; they never reimplement parsing.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any, Mapping

from app.models.job import Job
from app.pipeline.dedupe import canonicalize_url
from app.pipeline.remote_scope import classify_remote_scope
from app.pipeline.skills import SkillExtractor, get_default_skill_extractor

_PLACEHOLDER = {"n/a", "na", "none", "null", "-", "_", "unknown", "tbd", "to be determined", "not specified"}
_WHITESPACE_RE = re.compile(r"\s+")


_COUNTRY_NAMES = {
    "singapore", "united states", "united states of america", "us only", "usa", "u.s.a.", "us", "united kingdom", "uk", "u.k.",
    "australia", "india", "malaysia", "indonesia", "thailand", "philippines", "vietnam",
    "china", "japan", "south korea", "hong kong", "taiwan", "germany", "france",
    "netherlands", "spain", "italy", "ireland", "canada", "new zealand", "brazil",
    "mexico", "uae", "united arab emirates", "saudi arabia", "qatar", "switzerland",
    "sweden", "norway", "denmark", "finland", "belgium", "austria", "poland",
    "portugal", "turkey", "israel", "egypt", "south africa", "nigeria", "kenya",
    "bangladesh", "pakistan", "sri lanka", "nepal", "myanmar", "cambodia", "laos",
    "brunei", "greece", "hungary", "romania", "bulgaria", "czech republic", "peru",
    "chile", "argentina", "colombia", "panama", "costa rica", "jamaica", "iceland",
    "luxembourg", "monaco", "malta", "cyprus", "luxemburg", "saint helena",
}
_COUNTRY_DISPLAY = {
    "us": "United States", "usa": "United States", "u.s.a.": "United States",
    "us only": "United States", "united states of america": "United States",
    "uk": "United Kingdom", "u.k.": "United Kingdom", "uae": "United Arab Emirates",
}
_LOCATION_NOISE = {"remote", "on-site", "onsite", "hybrid", "work from home", "wfh",
                   "anywhere in the world", "worldwide", "us & canada"}

# Leading workplace marker with an optional separator: "Remote - United States"
# becomes "United States"; "Anywhere in the World" is consumed entirely.
_LOCATION_PREFIX_RE = re.compile(
    r"^(?:fully\s+remote|remote|work\s+from\s+home|wfh|anywhere\s+in\s+the\s+world|anywhere|worldwide|on[- ]?site|hybrid)\s*(?:[-:\u00b7|,]\s*)?",
    re.IGNORECASE,
)

# India city alias map: normalises alternate spellings to canonical city names.
# None means the token is noise and should be dropped entirely.
_INDIA_CITY_ALIASES: dict[str, str | None] = {
    "bangalore": "Bengaluru",
    "bengaluru": "Bengaluru",
    "bombay": "Mumbai",
    "new delhi": "Delhi",
    "delhi ncr": "Delhi",
    "ncr": None,
    "gurgaon": "Gurugram",
    "gurugram": "Gurugram",
    "calcutta": "Kolkata",
    "madras": "Chennai",
}
_SKILL_CAP = 50

_CURRENCY_MAP = {
    "sgd": "SGD", "s$": "SGD", "myr": "MYR", "rm": "MYR", "idr": "IDR", "inr": "INR",
    "₹": "INR", "thb": "THB", "vnd": "VND", "aud": "AUD", "a$": "AUD", "usd": "USD",
    "eur": "EUR", "€": "EUR", "gbp": "GBP", "£": "GBP", "jpy": "JPY", "¥": "JPY", "php": "PHP",
}
_SALARY_RANGE_RE = re.compile(r"([A-Za-z$£€₹¥]*)\s*([\d,]+)\s*(?:-|–|—|to)\s*[A-Za-z$£€₹¥]*\s*([\d,]+)")

_RELATIVE_RE = re.compile(r"^(?:(?:posted|published|active|listed)\s+)?(\d+)\s*(minute|hour|day|week|month|m|h|d|w)s?\s+ago$", re.IGNORECASE)


def clean_text(value: Any) -> str | None:
    """Collapse whitespace, strip, treat placeholders/empty as None."""
    if value is None:
        return None
    text = _WHITESPACE_RE.sub(" ", str(value)).strip()
    if not text or text.lower() in _PLACEHOLDER:
        return None
    return text


def make_job_id(source: str, source_job_id: str | None, url: str) -> str:
    return f"{source}:{source_job_id}" if source_job_id else f"{source}:{url}"


def parse_post_date(value: Any, *, reference: date | None = None) -> tuple[date | None, str | None]:
    """Parse ISO strings and relative dates ('Posted 3 days ago', 'Yesterday', 'Just now')."""
    raw = clean_text(value)
    if raw is None:
        return None, None
    ref = reference or date.today()
    try:
        return date.fromisoformat(raw), raw
    except ValueError:
        pass
    lowered = raw.lower()
    if lowered in {"today", "just now", "now"}:
        return ref, raw
    if lowered == "yesterday":
        return ref - timedelta(days=1), raw
    match = _RELATIVE_RE.match(lowered)
    if match:
        amount = int(match.group(1))
        unit = match.group(2)
        days = {"minute": 0, "hour": 0, "day": 1, "week": 7, "month": 30, "m": 0, "h": 0, "d": 1, "w": 7}[unit]
        return (ref if days == 0 else ref - timedelta(days=amount * days)), raw
    return None, raw


@dataclass
class LocationParts:
    country: str | None = None
    city: str | None = None
    state: str | None = None


def parse_location(value: Any) -> LocationParts:
    """Conservative best-effort location split. Never guesses on ambiguity."""
    raw = clean_text(value)
    if raw is None:
        return LocationParts()
    text = re.sub(r"\s*\([^)]*\)", "", raw)  # drop (Hybrid)/(Remote)
    text = _LOCATION_PREFIX_RE.sub("", text).strip()  # drop "Remote - " / "Anywhere ..." prefixes
    segments = [s.strip() for s in re.split(r"[,\u00b7|/]", text) if s.strip()]
    country = None
    for segment in segments:
        key = segment.lower()
        if key in _COUNTRY_NAMES:
            country = _COUNTRY_DISPLAY.get(key, segment)
            break
    rest = [s for s in segments if s.lower() not in _COUNTRY_NAMES and s.lower() not in _LOCATION_NOISE]
    city: str | None = None
    state: str | None = None
    if rest:
        if re.fullmatch(r"[A-Z]{2,3}", rest[0]):
            state = rest[0]
        else:
            raw_city = rest[0]
            alias_key = raw_city.lower()
            if alias_key in _INDIA_CITY_ALIASES:
                city = _INDIA_CITY_ALIASES[alias_key]  # None means noise, city stays None
            else:
                city = raw_city
            if len(rest) > 1 and re.fullmatch(r"[A-Z]{2,3}", rest[1]):
                state = rest[1]
    return LocationParts(country=country, city=city, state=state)


def parse_salary(value: Any) -> tuple[int | None, int | None, str | None, str | None]:
    """Extract (min, max, currency, raw) from free text like 'SGD 5,000 - 7,000 / month'."""
    raw = clean_text(value)
    if raw is None:
        return None, None, None, None
    match = _SALARY_RANGE_RE.search(raw)
    if not match:
        return None, None, None, raw
    currency = _CURRENCY_MAP.get(match.group(1).lower())
    try:
        low = int(match.group(2).replace(",", ""))
        high = int(match.group(3).replace(",", ""))
    except ValueError:
        return None, None, None, raw
    if low > high:
        low, high = high, low
    return low, high, currency, raw


def _clean_skills(
    value: Any,
    description: str | None = None,
    skills_extractor: SkillExtractor | None = None,
) -> list[str]:
    extractor = skills_extractor or get_default_skill_extractor()
    explicit = value if isinstance(value, list) else ([value] if value is not None else None)
    return extractor.extract_skills(description=description, explicit_skills=explicit)


def _parse_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, date):
        dt = datetime.combine(value, datetime.min.time())
    else:
        dt = datetime.fromisoformat(str(value))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def normalize_job(
    raw: Mapping[str, Any],
    *,
    source: str,
    skills_extractor: SkillExtractor | None = None,
) -> Job:
    """Map a raw record (keys = Job field names) to a canonical Job.

    Raises ValueError for missing required fields so the caller can skip
    + log the malformed record (PRD section 29).
    """
    title = clean_text(raw.get("job_title") or raw.get("title"))
    company = clean_text(raw.get("company")) or "Not Specified"
    location = clean_text(raw.get("location"))
    url = clean_text(raw.get("url"))
    for field, value in (("job_title", title), ("location", location), ("url", url)):
        if not value:
            raise ValueError(f"missing required field: {field}")

    raw_post_date = clean_text(raw.get("raw_post_date"))
    post_date = raw.get("post_date")
    if isinstance(post_date, str) and post_date:
        post_date, parsed_raw = parse_post_date(post_date)
        if raw_post_date is None:
            raw_post_date = parsed_raw
    elif post_date is None and raw_post_date:
        post_date, _ = parse_post_date(raw_post_date)

    loc = parse_location(location)
    salary_min, salary_max, salary_currency, salary_text = parse_salary(raw.get("salary_text"))
    scraped_at = _parse_datetime(raw.get("scraped_at")) or datetime.now(timezone.utc)
    source_job_id = clean_text(raw.get("source_job_id"))
    employment_type = clean_text(raw.get("employment_type"))
    workplace_type = clean_text(raw.get("workplace_type"))
    description_snippet = clean_text(raw.get("description_snippet") or raw.get("description"))

    job = Job(
        source=source,
        source_job_id=source_job_id,
        job_title=title,
        company=company,
        location=location,
        description_snippet=description_snippet,
        post_date=post_date,
        url=url,
        canonical_url=canonicalize_url(url),
        employment_type=employment_type.lower() if employment_type else None,
        workplace_type=workplace_type.lower() if workplace_type else None,
        salary_min=salary_min,
        salary_max=salary_max,
        salary_currency=salary_currency,
        salary_text=salary_text,
        skills=_clean_skills(raw.get("skills"), description=description_snippet, skills_extractor=skills_extractor),
        country=loc.country,
        city=loc.city,
        state=loc.state,
        scraped_at=scraped_at,
        raw_post_date=raw_post_date,
    )
    job.job_id = make_job_id(source, job.source_job_id, job.url)
    job.remote_scope = classify_remote_scope(
        job.location,
        workplace_type=job.workplace_type,
    )
    return job