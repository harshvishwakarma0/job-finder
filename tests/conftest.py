"""Shared fixtures: raw records and pre-normalized jobs for pipeline tests."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.pipeline.normalize import normalize_job  # noqa: E402


@pytest.fixture
def raw_jobs() -> list[dict]:
    return [
        {
            "source_job_id": "1001",
            "title": "Software Engineer",
            "company": "Example Pte Ltd",
            "location": "Singapore",
            "description_snippet": "Build cloud software with Python and AWS.",
            "raw_post_date": "2 days ago",
            "url": "https://www.linkedin.com/jobs/view/1001/?utm_source=jobalert&ref_campaign=alert",
            "skills": ["Python", "AWS", "docker"],
            "employment_type": "Full-time",
            "workplace_type": "Hybrid",
        },
        {
            "source_job_id": "1002",
            "title": "Sales Executive",
            "company": "Acme Trading",
            "location": "Singapore",
            "raw_post_date": "Posted 1 week ago",
            "url": "https://www.linkedin.com/jobs/view/1002/",
            "skills": [],
        },
        {
            "source_job_id": "1003",
            "title": "Data Engineer",
            "company": "DataWorks",
            "location": "Singapore",
            "description_snippet": "Build data pipelines with SQL and Spark.",
            "raw_post_date": "3 days ago",
            "url": "https://www.linkedin.com/jobs/view/1003/",
            "skills": ["SQL", "Python"],
        },
        {
            # duplicate of 1001: same URL once tracking params are stripped
            "source_job_id": "7999",
            "title": "Software Engineer",
            "company": "Example Pte Ltd",
            "location": "Singapore",
            "description_snippet": "Same opening reposted by the aggregator.",
            "raw_post_date": "Today",
            "url": "https://www.linkedin.com/jobs/view/1001/",
            "skills": ["Python"],
        },
    ]


@pytest.fixture
def sample_jobs(raw_jobs) -> list:
    """Normalized jobs incl. a cross-source fingerprint collision."""
    jobs = [normalize_job(raw, source="linkedin") for raw in raw_jobs]
    jobs.append(normalize_job(
        {
            "source_job_id": "A1",
            "title": "Software Engineer",
            "company": "Example Pte Ltd",
            "location": "Singapore, Singapore",
            "raw_post_date": "5 days ago",
            "url": "https://www.jobstreet.com.sg/job/example-software-engineer-A1",
        },
        source="jobstreet",
    ))
    return jobs