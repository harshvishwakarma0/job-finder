"""Synthetic detail page HTML fixtures for JobStreet SG dataset (Stage D3)."""
from __future__ import annotations

_JOBSTREET_DETAIL_FIXTURES: dict[str, str] = {
    "JS-9001": """<!DOCTYPE html>
<html>
<body>
  <div data-automation="jobDescription" class="job-description">
    GovTech Singapore is hiring a Software Engineer. Build enterprise cloud microservices using Python, AWS, Docker, and React.
  </div>
  <span data-automation="jobWorkType">Full-time</span>
  <span data-automation="jobWorkplaceType">Hybrid</span>
  <span data-automation="jobSalary">SGD 6,000 - 9,000</span>
</body>
</html>""",
    "JS-9002": """<!DOCTYPE html>
<html>
<body>
  <div data-automation="jobDescription" class="job-description">
    DBS Bank SG is hiring a Backend Developer in Singapore. Design core banking microservices using Go, Python, and PostgreSQL.
  </div>
  <span data-automation="jobWorkType">Full-time</span>
  <span data-automation="jobWorkplaceType">On-site</span>
  <span data-automation="jobSalary">SGD 7,000 - 10,000</span>
</body>
</html>""",
    "JS-9003": """<!DOCTYPE html>
<html>
<body>
  <div data-automation="jobDescription" class="job-description">
    Grab Singapore is hiring a Frontend Developer. Build modern consumer web apps using React, TypeScript, Redux, and GraphQL.
  </div>
  <span data-automation="jobWorkType">Full-time</span>
  <span data-automation="jobWorkplaceType">Hybrid</span>
  <span data-automation="jobSalary">SGD 6,500 - 8,500</span>
</body>
</html>""",
    "JS-9004": """<!DOCTYPE html>
<html>
<body>
  <div data-automation="jobDescription" class="job-description">
    Sea Group SG is seeking a DevOps Engineer. Automated infrastructure deployment using Terraform, AWS, and Kubernetes.
  </div>
  <span data-automation="jobWorkType">Full-time</span>
  <span data-automation="jobWorkplaceType">Hybrid</span>
</body>
</html>""",
    "JS-9005": """<!DOCTYPE html>
<html>
<body>
  <div data-automation="jobDescription" class="job-description">
    Analytics Corp SG is seeking a Data Engineer to construct Snowflake and Spark ETL pipelines.
  </div>
</body>
</html>""",
}

_DEFAULT_JS_DETAIL = """<!DOCTYPE html>
<html>
<body>
  <div data-automation="jobDescription" class="job-description">
    Detailed job description for JobStreet Singapore technology position.
  </div>
  <span data-automation="jobWorkType">Full-time</span>
  <span data-automation="jobWorkplaceType">Hybrid</span>
</body>
</html>"""


def get_jobstreet_detail_html_for_url(url: str) -> str:
    """Return synthetic detail HTML matching the job ID extracted from the URL."""
    for job_id, html in _JOBSTREET_DETAIL_FIXTURES.items():
        if job_id.lower() in url.lower() or f"/job/{job_id.lower()}" in url.lower():
            return html
    return _DEFAULT_JS_DETAIL
