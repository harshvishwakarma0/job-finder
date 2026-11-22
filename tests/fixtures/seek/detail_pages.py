"""Synthetic detail page HTML fixtures for SEEK Australia dataset (Stage D4A)."""
from __future__ import annotations

_SEEK_DETAIL_FIXTURES: dict[str, str] = {
    "SEEK-8001": """<!DOCTYPE html>
<html>
<body>
  <div data-automation="jobDescription" class="job-description">
    ABC Pty Ltd is seeking a Software Engineer in Sydney. Build scalable cloud microservices with Python, AWS, Docker, and React.
  </div>
  <span data-automation="jobWorkType">Full-time</span>
  <span data-automation="jobWorkplaceType">Hybrid</span>
  <span data-automation="jobSalary">AUD 120,000 - 150,000</span>
</body>
</html>""",
    "SEEK-8002": """<!DOCTYPE html>
<html>
<body>
  <div data-automation="jobDescription" class="job-description">
    Atlassian Australia is hiring a Backend Developer in Sydney. Design cloud platforms using Java, Go, Kubernetes, and PostgreSQL.
  </div>
  <span data-automation="jobWorkType">Full-time</span>
  <span data-automation="jobWorkplaceType">Hybrid</span>
  <span data-automation="jobSalary">AUD 140,000 - 180,000</span>
</body>
</html>""",
    "SEEK-8003": """<!DOCTYPE html>
<html>
<body>
  <div data-automation="jobDescription" class="job-description">
    Canva AU in Melbourne is seeking a Data Engineer to scale PySpark, Snowflake, and AWS data pipelines.
  </div>
  <span data-automation="jobWorkType">Full-time</span>
  <span data-automation="jobWorkplaceType">On-site</span>
  <span data-automation="jobSalary">AUD 130,000 - 160,000</span>
</body>
</html>""",
    "SEEK-8004": """<!DOCTYPE html>
<html>
<body>
  <div data-automation="jobDescription" class="job-description">
    Telstra AU is seeking a Cloud DevOps Engineer in Brisbane. Build infrastructure automation with Terraform, AWS, and Docker.
  </div>
  <span data-automation="jobWorkType">Full-time</span>
  <span data-automation="jobWorkplaceType">Hybrid</span>
</body>
</html>""",
    "SEEK-8005": """<!DOCTYPE html>
<html>
<body>
  <div data-automation="jobDescription" class="job-description">
    Xero AU is hiring a Remote Frontend Developer. Build responsive Australian SaaS web apps with React, TypeScript, and GraphQL.
  </div>
  <span data-automation="jobWorkType">Full-time</span>
  <span data-automation="jobWorkplaceType">Remote</span>
  <span data-automation="jobSalary">AUD 115,000 - 145,000</span>
</body>
</html>""",
}

_DEFAULT_SEEK_DETAIL = """<!DOCTYPE html>
<html>
<body>
  <div data-automation="jobDescription" class="job-description">
    Detailed job description for SEEK Australia technology role.
  </div>
  <span data-automation="jobWorkType">Full-time</span>
  <span data-automation="jobWorkplaceType">Hybrid</span>
</body>
</html>"""


def get_seek_detail_html_for_url(url: str) -> str:
    """Return synthetic detail HTML matching the job ID extracted from the URL."""
    for job_id, html in _SEEK_DETAIL_FIXTURES.items():
        if job_id.lower() in url.lower() or f"/job/{job_id.lower()}" in url.lower():
            return html
    return _DEFAULT_SEEK_DETAIL
