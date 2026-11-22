"""Remote scope classification and US eligibility model tests (Stage D4C).

Core rule: "Remote" alone never implies US eligibility; eligibility and
scope are inferred only from explicit geography evidence.
"""
from __future__ import annotations

from app.pipeline.normalize import parse_location
from app.pipeline.remote_scope import (
    NOT_US_ELIGIBLE,
    SCOPE_MULTI_COUNTRY,
    SCOPE_NORTH_AMERICA,
    SCOPE_UNKNOWN,
    SCOPE_US_AND_CANADA,
    SCOPE_US_ONLY,
    SCOPE_WORLDWIDE,
    US_ELIGIBLE,
    classify_remote_scope,
    format_remote_scope,
    us_eligibility,
)


# --- scope classification --------------------------------------------------

def test_remote_alone_is_unknown_scope():
    assert classify_remote_scope("Remote") == SCOPE_UNKNOWN
    assert classify_remote_scope("Remote", workplace_type="remote") == SCOPE_UNKNOWN


def test_remote_us_only():
    assert classify_remote_scope("Remote - United States") == SCOPE_US_ONLY
    assert classify_remote_scope("Remote - US Only") == SCOPE_US_ONLY
    assert classify_remote_scope("Remote - USA") == SCOPE_US_ONLY
    assert classify_remote_scope("Remote - United States of America") == SCOPE_US_ONLY


def test_remote_us_and_canada():
    assert classify_remote_scope("Remote - United States and Canada") == SCOPE_US_AND_CANADA
    assert classify_remote_scope("Remote - US & Canada") == SCOPE_US_AND_CANADA


def test_remote_north_america():
    assert classify_remote_scope("Remote - North America") == SCOPE_NORTH_AMERICA


def test_remote_worldwide():
    assert classify_remote_scope("Anywhere in the World") == SCOPE_WORLDWIDE
    assert classify_remote_scope("Worldwide") == SCOPE_WORLDWIDE


def test_remote_multi_country():
    assert classify_remote_scope("Remote - United States and United Kingdom") == SCOPE_MULTI_COUNTRY


def test_canada_only_is_not_us_scope():
    # Canada-only: NOT a US scope (None), and NOT US-eligible.
    assert classify_remote_scope("Canada") is None
    assert classify_remote_scope("Remote - Canada") is None


def test_non_remote_job_gets_no_scope():
    assert classify_remote_scope("New York, NY, United States") is None
    assert classify_remote_scope("Singapore") is None


def test_region_parameter_is_evidence():
    assert classify_remote_scope("Remote", region="United States") == SCOPE_US_ONLY


def test_format_remote_scope_labels():
    assert format_remote_scope(SCOPE_US_ONLY) == "US Only"
    assert format_remote_scope(SCOPE_WORLDWIDE) == "Worldwide"
    assert format_remote_scope(None) == "Unknown"
    assert format_remote_scope("BOGUS") == "Unknown"


# --- US eligibility --------------------------------------------------------

def test_eligibility_remote_alone_unknown():
    assert us_eligibility("Remote") == "UNKNOWN"


def test_eligibility_us_evidence():
    assert us_eligibility("Remote - United States") == US_ELIGIBLE
    assert us_eligibility("Remote - US Only") == US_ELIGIBLE
    assert us_eligibility("Remote - North America") == US_ELIGIBLE


def test_eligibility_worldwide_eligible():
    # A worldwide listing is US-eligible, but its scope stays WORLDWIDE.
    assert us_eligibility("Anywhere in the World") == US_ELIGIBLE
    assert classify_remote_scope("Anywhere in the World") == SCOPE_WORLDWIDE


def test_eligibility_canada_not_eligible():
    assert us_eligibility("Remote - Canada") == NOT_US_ELIGIBLE
    assert us_eligibility("Canada") == NOT_US_ELIGIBLE


def test_eligibility_other_country_not_eligible():
    assert us_eligibility("Remote - United Kingdom") == NOT_US_ELIGIBLE


def test_eligibility_empty_unknown():
    assert us_eligibility(None) == "UNKNOWN"
    assert us_eligibility("") == "UNKNOWN"


# --- parse_location integration -------------------------------------------

def test_parse_location_remote_us_prefix_stripped():
    parts = parse_location("Remote - United States")
    assert parts.country == "United States"
    assert parts.city is None


def test_parse_location_remote_canada():
    parts = parse_location("Remote - Canada")
    assert parts.country == "Canada"
    assert parts.city is None


def test_parse_location_remote_singapore_unchanged():
    # Regression: existing behavior for non-US sources must not change.
    parts = parse_location("Remote, Singapore")
    assert parts.country == "Singapore"
    assert parts.city is None


def test_parse_location_usa_variants():
    assert parse_location("USA").country == "United States"
    assert parse_location("US Only").country == "United States"
    assert parse_location("United States of America").country == "United States"


def test_parse_location_anywhere_in_world_dropped():
    parts = parse_location("Anywhere in the World")
    assert parts.country is None
    assert parts.city is None