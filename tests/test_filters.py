import pytest

from app.core.config import FiltersConfig
from app.pipeline.filter import FilterEngine
from app.pipeline.normalize import normalize_job


def _engine(*, excludes: list[str] | None = None, **category_overrides) -> FilterEngine:
    categories = {
        "software_engineering": {"include": ["software engineer", "backend developer"]},
        "data": {"include": ["data engineer"]},
        "infrastructure": {"include": ["devops engineer"]},
    }
    categories.update(category_overrides)
    config = FiltersConfig(
        categories=categories,
        exclude_title_keywords=["sales executive"] if excludes is None else excludes,
    )
    return FilterEngine(config)


def _job(title, *, company="Acme", location="Singapore", country=None, employment=None, workplace=None):
    raw = {
        "title": title, "company": company, "location": location,
        "url": f"https://x.io/job/{title.replace(' ', '-')}",
    }
    if country:
        raw["location"] = location
    job = normalize_job(raw, source="linkedin")
    if country:
        job.country = country
    job.employment_type = employment
    job.workplace_type = workplace
    return job


def test_include_matches_first_category():
    decision = _engine().apply(_job("Senior Software Engineer"))
    assert decision.matched
    assert decision.category == "software_engineering"
    assert decision.reason == "included"


def test_no_category_match():
    decision = _engine().apply(_job("Barista"))
    assert not decision.matched
    assert decision.reason == "no_category_match"


def test_global_exclude_keyword():
    # PRD 11 order: include rules run first; exclude fires inside a matched category
    engine = _engine(software_engineering={"include": ["engineer"]}, excludes=["sales"])
    decision = engine.apply(_job("Software Sales Engineer"))
    assert not decision.matched
    assert decision.reason == "excluded_keyword"
    assert decision.keyword == "sales"


def test_per_category_exclude():
    engine = _engine(data={"include": ["data", "analyst"], "exclude": ["manager"]})
    assert engine.apply(_job("Data Analyst")).matched
    assert not engine.apply(_job("Data Analyst Manager")).matched


def test_location_country_filter():
    engine = FilterEngine(FiltersConfig(categories={"data": {"include": ["engineer"]}}, location={"countries": ["Singapore"]}))
    assert engine.apply(_job("Data Engineer", country="Singapore")).matched
    assert engine.apply(_job("Data Engineer", country="India")).reason == "excluded_location"
    # unknown country is not an exclusion (no fabrication from parse limits)
    assert engine.apply(_job("Data Engineer", country=None)).matched


def test_employment_and_workplace_rules():
    engine = _engine(software_engineering={
        "include": ["software engineer"], "employment_types": ["full-time"], "workplace_types": ["hybrid"],
    })
    assert engine.apply(_job("Software Engineer", employment="full-time", workplace="hybrid")).matched
    assert engine.apply(_job("Software Engineer", employment="contract")).reason == "excluded_employment_type"
    assert engine.apply(_job("Software Engineer", workplace="on-site")).reason == "excluded_workplace_type"
    # job without the value passes (nothing to compare)
    assert engine.apply(_job("Software Engineer")).matched


def test_new_category_is_config_only():
    engine = _engine(ai={"include": ["machine learning engineer"]})
    decision = engine.apply(_job("Machine Learning Engineer"))
    assert decision.matched
    assert decision.category == "ai"


def test_no_categories_rejects_everything():
    engine = FilterEngine(FiltersConfig(categories={}))
    assert not engine.apply(_job("Software Engineer")).matched


def test_match_category_helper():
    engine = _engine()
    assert engine.match_category("Senior Data Engineer") == ("data", "data engineer")
    assert engine.match_category("Barista") == (None, None)