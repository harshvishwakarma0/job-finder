from datetime import date, datetime, timezone

import pytest
from pydantic import ValidationError

from app.models.job import Job
from app.models.run import RunRecord


def _job(**overrides) -> Job:
    data = {
        "source": "linkedin",
        "source_job_id": "42",
        "job_title": "Software Engineer",
        "company": "Acme Pte Ltd",
        "location": "Singapore",
        "url": "https://www.linkedin.com/jobs/view/42/",
    }
    data.update(overrides)
    return Job(**data)


def test_job_required_fields():
    job = _job()
    assert job.job_title == "Software Engineer"
    assert job.skills == []
    assert job.post_date is None
    assert job.salary_min is None
    assert job.data_quality_score is None


def test_job_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        _job(made_up_field="boom")


def test_job_date_coercion():
    job = _job(post_date="2026-08-12", scraped_at="2026-08-12T00:00:00Z")
    assert job.post_date == date(2026, 8, 12)
    assert job.scraped_at == datetime(2026, 8, 12, tzinfo=timezone.utc)


def test_job_rejects_bad_date():
    with pytest.raises(ValidationError):
        _job(post_date="two days ago")


def test_run_record_defaults_and_finish():
    run = RunRecord(source="linkedin", location="Singapore")
    assert run.status == "pending"
    assert len(run.run_id) == 12
    run.finish("success", final_records=10, discovered=12)
    assert run.status == "success"
    assert run.final_records == 10
    assert run.finished_at is not None


def test_run_summary_render():
    run = RunRecord(source="linkedin")
    run.finish("success", discovered=5, final_records=3, output_files=["output/jobs.csv"])
    text = run.render()
    assert "JOB INTELLIGENCE RUN" in text
    assert "Status" in text and "SUCCESS" in text
    assert "output/jobs.csv" in text