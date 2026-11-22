import pytest

from app.models.job import Job
from app.pipeline.validate import validate_all, validate_job


def _job(url="https://x.io/job/1", **overrides) -> Job:
    data = {
        "job_id": "linkedin:1",
        "source": "linkedin",
        "source_job_id": "1",
        "job_title": "Software Engineer",
        "company": "Acme",
        "location": "Singapore",
        "url": url,
    }
    if "title" in overrides:
        overrides["job_title"] = overrides.pop("title")
    data.update(overrides)
    return Job(**data)


def test_valid_job_no_issues():
    assert validate_job(_job(post_date="2026-08-01")) == []


def test_missing_required_fields():
    issues = validate_job(_job(title="  ", company="", location=""))
    codes = {i.code for i in issues}
    assert codes == {"missing"}


def test_invalid_url():
    issues = validate_job(_job(url="not-a-url"))
    assert issues[0].code == "invalid_url"


def test_placeholder_text_detected():
    issues = validate_job(_job(description_snippet="This job is no longer available. Move on."))
    assert any(i.code == "placeholder" for i in issues)


def test_title_too_long():
    issues = validate_job(_job(title="x" * 301))
    assert any(i.code == "too_long" for i in issues)


def test_malformed_unicode_detected():
    issues = validate_job(_job(company="Acme\uD800"))
    assert any(i.code == "malformed_unicode" for i in issues)


def test_null_optional_fields_are_fine():
    job = _job()
    assert validate_job(job) == []
    job.post_date = None
    assert validate_job(job) == []


def test_quality_score_drops_per_issue():
    good = _job()
    validate_all([good])
    assert good.data_quality_score == 1.0
    bad = _job(url="nope")
    validate_all([bad])
    assert bad.data_quality_score == 0.9
    worse = _job(url="nope", title="x" * 301)
    validate_all([worse])
    assert worse.data_quality_score == 0.8


def test_validate_all_report():
    jobs = [_job("https://x.io/job/1"), _job("https://x.io/job/1"), _job("https://x.io/job/2", title="Bad")]
    jobs[2].job_title = "  "
    report = validate_all(jobs)
    assert report.checked == 3
    assert report.valid == 2  # dup URL is a batch-level count, not a record-level issue
    assert report.duplicate_urls == 1
    assert report.counters["missing"] == 1
    assert report.dates_valid == 0
    uniq = {i.code for i in report.issues}
    assert "missing" in uniq


def test_validate_all_counts_valid_dates():
    jobs = [_job(post_date="2026-08-01"), _job()]
    report = validate_all(jobs)
    assert report.dates_valid == 1