"""Offline parser tests against tests/fixtures/linkedin/jobs_page.html."""
from pathlib import Path

from app.sources.linkedin_parser import parse_job_detail, parse_jobs_page
from app.sources.selectors import load_selectors, extract_job_id

FIXTURE = Path(__file__).parent / "fixtures" / "linkedin" / "jobs_page.html"
SELECTORS = load_selectors("linkedin")


def _parse():
    return parse_jobs_page(FIXTURE.read_text(encoding="utf-8"), SELECTORS)


def test_normal_job_card():
    records, stats = _parse()
    first = records[0]
    assert first["job_title"] == "Software Engineer"
    assert first["company"] == "Example Pte Ltd"
    assert first["location"] == "Singapore (Hybrid)"
    assert first["source_job_id"] == "4001"
    assert first["url"] == "https://www.linkedin.com/jobs/view/4001/?refId=abc&position=1&trackingId=xyz"
    assert first["raw_post_date"] == "2 days ago"
    assert first["workplace_type"] == "hybrid"


def test_optional_fields_default_to_none():
    record = _parse()[0][0]
    # card mode has no description/employment/salary on the listing
    assert record["description_snippet"] is None
    assert record["employment_type"] is None
    assert record["salary_text"] is None


def test_alternate_markup_uses_fallback_selectors():
    second = _parse()[0][1]
    assert second["job_title"] == "Backend Developer"
    assert second["company"] == "Acme Systems Pte Ltd"
    assert second["location"] == "Singapore, Singapore"
    assert second["url"] == "https://www.linkedin.com/jobs/view/4002/?utm_source=datafeed"
    assert second["workplace_type"] is None  # no (parens) in location


def test_missing_optional_field_is_none():
    third = _parse()[0][2]
    assert third["job_title"] == "Frontend Developer"
    assert third["company"] is None
    assert third["url"] == "https://www.linkedin.com/jobs/view/4003/"


def test_malformed_url_preserved_for_validation():
    malformed = _parse()[0][3]
    assert malformed["job_title"] == "DevOps Engineer"
    assert malformed["url"] == ""  # validator/normalizer decides


def test_duplicate_card_parsed_but_marked():
    records, _ = _parse()
    urls = [r["url"] for r in records]
    assert urls.count("https://www.linkedin.com/jobs/view/4001/?refId=abc&position=1&trackingId=xyz") == 1
    assert urls.count("https://www.linkedin.com/jobs/view/4001/?refId=def") == 1
    ids = [r["source_job_id"] for r in records]
    assert ids.count("4001") == 2  # adapter/dedupe layer collapses these


def test_empty_card_skipped():
    records, stats = _parse()
    assert stats.skipped_empty == 1
    assert len(records) == 9
    assert any("skipped" in d for d in stats.diagnostics)


def test_extract_job_id_fallback_from_url():
    from bs4 import BeautifulSoup

    card = BeautifulSoup('<a href="https://www.linkedin.com/jobs/view/778899/">x</a>', "html.parser")
    assert extract_job_id(card.find("a"), "https://www.linkedin.com/jobs/view/778899/") == "778899"
    assert extract_job_id(card.find("a"), "https://example.com/other") is None


def test_parse_job_detail():
    html = FIXTURE.read_text(encoding="utf-8")
    extras = parse_job_detail(html, SELECTORS)
    assert extras.get("description_snippet") == "This is the full job description for the detail page fixture."