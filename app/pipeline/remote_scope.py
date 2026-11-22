"""Remote eligibility scope model (Stage D4C, PRD section 8).

Separates location/eligibility evidence from the raw `location` string so a
worldwide job is never conflated with a U.S.-only job, and U.S. eligibility
is never inferred merely because a listing is remote.

Scope values are conservative: they are only set from explicit source
evidence. A bare "Remote" with no geography stays UNKNOWN; a Canada-only
listing gets no US scope (None) and is NOT_US_ELIGIBLE.

Scope values:
    US_ONLY          - location evidence points to the United States only
    US_AND_CANADA    - evidence points to the United States and Canada
    NORTH_AMERICA    - evidence points to North America
    WORLDWIDE        - "Anywhere in the World" / "Worldwide"
    MULTI_COUNTRY    - the United States plus one or more other countries
    UNKNOWN          - remote, but no geography evidence
    None             - not a US-relevant remote scope (non-US country, or
                       a non-remote workplace)
"""
from __future__ import annotations

import re

SCOPE_US_ONLY = "US_ONLY"
SCOPE_US_AND_CANADA = "US_AND_CANADA"
SCOPE_NORTH_AMERICA = "NORTH_AMERICA"
SCOPE_WORLDWIDE = "WORLDWIDE"
SCOPE_MULTI_COUNTRY = "MULTI_COUNTRY"
SCOPE_UNKNOWN = "UNKNOWN"

US_ELIGIBLE = "US_ELIGIBLE"
NOT_US_ELIGIBLE = "NOT_US_ELIGIBLE"

_WORLDWIDE_RE = re.compile(r"anywhere\s+in\s+the\s+world|worldwide", re.IGNORECASE)
_NORTH_AMERICA_RE = re.compile(r"north\s+america", re.IGNORECASE)
_US_RE = re.compile(
    r"\b(?:united\s+states(?:\s+of\s+america)?|usa|u\.?s\.?a\.?|u\.?s\.?)\b"
    r"|\bus\s+only\b",
    re.IGNORECASE,
)
_CANADA_RE = re.compile(r"\bcanada\b", re.IGNORECASE)
_OTHER_COUNTRY_RE = re.compile(
    r"\b(?:united\s+kingdom|uk|australia|germany|france|india|japan|brazil|"
    r"mexico|spain|netherlands|ireland|poland|portugal|israel|singapore|"
    r"new\s+zealand|sweden|norway|denmark|finland|belgium|austria|"
    r"switzerland|italy)\b",
    re.IGNORECASE,
)

_REMOTE_WORKPLACES = {"remote", "fully remote", "work from home", "wfh"}
_REMOTE_RE = re.compile(r"\bremote\b", re.IGNORECASE)


def _evidence_text(location: str | None, region: str | None) -> str:
    return " ".join(part for part in (location, region) if part)


def classify_remote_scope(
    location: str | None,
    *,
    region: str | None = None,
    workplace_type: str | None = None,
) -> str | None:
    """Classify remote geographic scope from explicit location evidence.

    Returns None when the listing is not remote or evidence points to a
    non-US geography (e.g. Canada-only), so `None` never means "US".
    """
    evidence = _evidence_text(location, region)
    is_remote = bool(
        (workplace_type and workplace_type.strip().lower() in _REMOTE_WORKPLACES)
        or _REMOTE_RE.search(evidence)
        or _WORLDWIDE_RE.search(evidence)
    )
    if not is_remote:
        return None

    text = " ".join(evidence.lower().split())
    if not text or text in _REMOTE_WORKPLACES:
        return SCOPE_UNKNOWN
    if _WORLDWIDE_RE.search(text):
        return SCOPE_WORLDWIDE
    if _NORTH_AMERICA_RE.search(text):
        return SCOPE_NORTH_AMERICA

    has_us = bool(_US_RE.search(text))
    has_canada = bool(_CANADA_RE.search(text))
    has_other = bool(_OTHER_COUNTRY_RE.search(text))
    if has_us:
        if has_canada and not has_other:
            return SCOPE_US_AND_CANADA
        if has_other:
            return SCOPE_MULTI_COUNTRY
        return SCOPE_US_ONLY
    if has_canada or has_other:
        return None
    return SCOPE_UNKNOWN


def us_eligibility(
    location: str | None,
    *,
    region: str | None = None,
) -> str:
    """US_ELIGIBLE / NOT_US_ELIGIBLE / UNKNOWN from explicit evidence only.

    A worldwide listing is US_ELIGIBLE (US candidates may apply) but its
    remote_scope remains WORLDWIDE - the two concepts stay distinct.
    """
    text = " ".join(_evidence_text(location, region).lower().split())
    if not text or text in _REMOTE_WORKPLACES:
        return "UNKNOWN"
    if _US_RE.search(text) or _NORTH_AMERICA_RE.search(text) or _WORLDWIDE_RE.search(text):
        return US_ELIGIBLE
    if _CANADA_RE.search(text) or _OTHER_COUNTRY_RE.search(text):
        return NOT_US_ELIGIBLE
    return "UNKNOWN"


_SCOPE_LABELS = {
    SCOPE_US_ONLY: "US Only",
    SCOPE_US_AND_CANADA: "US & Canada",
    SCOPE_NORTH_AMERICA: "North America",
    SCOPE_WORLDWIDE: "Worldwide",
    SCOPE_MULTI_COUNTRY: "Multi-Country",
    SCOPE_UNKNOWN: "Unknown",
}


def format_remote_scope(scope: str | None) -> str:
    """Human label for dashboard display (None -> 'Unknown')."""
    return _SCOPE_LABELS.get(scope or "", "Unknown")