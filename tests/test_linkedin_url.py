import pytest

from app.sources.linkedin import build_search_url


def test_basic_url():
    url = build_search_url("software engineer", location="Singapore")
    assert url == "https://www.linkedin.com/jobs/search/?keywords=software+engineer&location=Singapore"


def test_keyword_list_joined():
    url = build_search_url(["backend", "frontend"], location="Singapore")
    assert "keywords=backend+frontend" in url


def test_special_characters_are_encoded():
    url = build_search_url("full stack developer & architect", location="Singapore")
    assert "+" in url and "%26" in url
    assert " " not in url.split("?")[1]


def test_page_param():
    assert "page=3" in build_search_url("engineer", page=3)


def test_page_zero_is_omitted():
    assert "page=" not in build_search_url("engineer", page=0)


def test_date_filter():
    assert "f_TPR=r604800" in build_search_url("engineer", date_filter="7d")
    assert "f_TPR=r86400" in build_search_url("engineer", date_filter="24h")


def test_date_filter_invalid():
    with pytest.raises(ValueError):
        build_search_url("engineer", date_filter="last-year")


def test_employment_and_workplace_filters():
    url = build_search_url("engineer", employment_type="full-time", workplace_type="remote")
    assert "f_JT=F" in url and "f_WT=2" in url


def test_filter_names_are_case_insensitive():
    assert "f_JT=F" in build_search_url("engineer", employment_type="Full-Time")


def test_invalid_filters_rejected():
    with pytest.raises(ValueError):
        build_search_url("engineer", employment_type="weird")
    with pytest.raises(ValueError):
        build_search_url("engineer", workplace_type="none")


def test_geo_id():
    assert "geoId=102454443" in build_search_url("engineer", geo_id="102454443")