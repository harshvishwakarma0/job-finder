"""Selector loading + health check (PRD sections 17-18)."""
from pathlib import Path

from bs4 import BeautifulSoup

from app.sources.selectors import check_selector_health, first_match, load_selectors

FIXTURE = Path(__file__).parent / "fixtures" / "linkedin" / "jobs_page.html"


def test_load_selectors_has_chains():
    selectors = load_selectors("linkedin")
    assert "job_card" in selectors and "title" in selectors and "url" in selectors
    assert isinstance(selectors["job_card"], list) and len(selectors["job_card"]) >= 2


def test_missing_selector_file_raises():
    import pytest

    with pytest.raises(FileNotFoundError):
        load_selectors("nonexistent")


def test_health_all_pass_on_fixture():
    html = FIXTURE.read_text(encoding="utf-8")
    report = check_selector_health(html, load_selectors("linkedin"))
    assert report.healthy == len(report.fields)
    assert report.healthy == 9  # job_card, title, company, location, date, url, description, employment_type, workplace_type
    job_card = next(f for f in report.fields if f.field == "job_card")
    assert job_card.ok and job_card.matched == 10


def test_health_reports_failures():
    from app.sources.selectors import SelectorSet

    broken = SelectorSet({"title": ["h3.does-not-exist"]})
    report = check_selector_health(FIXTURE.read_text(encoding="utf-8"), broken)
    field = report.fields[0]
    assert not field.ok
    assert field.matched == 0
    assert field.tested == ["h3.does-not-exist"]


def test_health_render_mentions_config_file():
    html = FIXTURE.read_text(encoding="utf-8")
    from app.sources.selectors import SelectorSet

    broken = SelectorSet({"title": ["h3.nope"]})
    text = check_selector_health(html, broken).render("LinkedIn")
    assert "FAIL" in text and "Update config/selectors/linkedin.yaml" in text


def test_first_match_walks_fallback_chain():
    soup = BeautifulSoup('<div><span class="a">one</span><span class="b">two</span></div>', "html.parser")
    assert first_match(soup, [".zzz", ".a", ".b"]) == "one"
    assert first_match(soup, [".zzz"]) is None
    assert first_match(soup, [".a", ".b"], attribute="data-x") is None