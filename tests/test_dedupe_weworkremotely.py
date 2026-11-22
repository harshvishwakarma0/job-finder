"""We Work Remotely cross-source deduplication and provenance tests (Stage D4C)."""
from __future__ import annotations

from app.models.job import Job
from app.pipeline.dedupe import DuplicateDetector


def _wwr_job(url: str = "https://weworkremotely.com/remote-jobs/example-ai/devops-engineer", **overrides) -> Job:
    base = dict(
        source="weworkremotely",
        source_job_id="devops-engineer",
        job_title="DevOps Engineer",
        company="Example AI",
        location="Remote - United States",
        country="United States",
        description_snippet="Run Kubernetes clusters and CI/CD with Terraform and AWS.",
        url=url,
        remote_scope="US_ONLY",
        skills=["Kubernetes", "Terraform"],
    )
    base.update(overrides)
    return Job(**base)


def test_wwr_duplicate_url_merges_with_linkedin():
    """Same canonical URL posted on WWR and LinkedIn merges into one record."""
    detector = DuplicateDetector()
    shared_url = "https://weworkremotely.com/remote-jobs/example-ai/devops-engineer"
    li = Job(
        source="linkedin",
        source_job_id="LI-5001",
        job_title="DevOps Engineer",
        company="Example AI",
        location="Remote - United States",
        country="United States",
        url=shared_url,
        skills=["AWS"],
    )
    wwr = _wwr_job(shared_url)

    d1 = detector.check(li)
    d2 = detector.check(wwr)

    assert d1.duplicate is False
    assert d2.duplicate is True
    assert d2.reason == "duplicate_url"

    # Provenance aggregation
    assert li.duplicate_source_count == 2
    assert "weworkremotely" in li.sources
    assert "linkedin" in li.sources
    assert "Kubernetes" in li.skills
    assert "Terraform" in li.skills


def test_wwr_fingerprint_duplicate_with_other_source():
    """Same company + title + location on a different URL is still caught."""
    detector = DuplicateDetector()
    li = Job(
        source="linkedin",
        source_job_id="LI-5002",
        job_title="DevOps Engineer",
        company="Example AI",
        location="Remote - United States",
        country="United States",
        url="https://www.linkedin.com/jobs/view/5002",
        skills=["AWS"],
    )
    wwr = _wwr_job(url="https://weworkremotely.com/remote-jobs/example-ai/devops-engineer-2")

    d1 = detector.check(li)
    d2 = detector.check(wwr)

    assert d2.duplicate is True
    assert d2.reason in ("duplicate_url", "duplicate_fingerprint", "duplicate_similarity")
    assert "weworkremotely" in li.sources


def test_wwr_distinct_roles_same_company_not_duplicate():
    """Different roles at the same company must stay distinct."""
    detector = DuplicateDetector()
    j1 = _wwr_job(url="https://weworkremotely.com/remote-jobs/example-ai/devops-engineer")
    j2 = _wwr_job(
        url="https://weworkremotely.com/remote-jobs/example-ai/staff-software-engineer",
        source_job_id="staff-software-engineer",
        job_title="Staff Software Engineer",
        skills=["Python"],
    )

    d1 = detector.check(j1)
    d2 = detector.check(j2)
    assert d1.duplicate is False
    assert d2.duplicate is False


def test_wwr_canada_vs_us_scope_not_duplicate():
    """Same title/company but different remote scope must not merge."""
    detector = DuplicateDetector()
    j1 = _wwr_job()
    j2 = _wwr_job(
        url="https://weworkremotely.com/remote-jobs/example-ai/devops-engineer-ca",
        source_job_id="devops-engineer-ca",
        location="Remote - Canada",
        country="Canada",
        remote_scope=None,
    )

    d1 = detector.check(j1)
    d2 = detector.check(j2)
    assert d1.duplicate is False
    assert d2.duplicate is False