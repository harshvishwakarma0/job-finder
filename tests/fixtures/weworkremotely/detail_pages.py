"""Synthetic detail page HTML fixtures for We Work Remotely (Stage D4C).

Mirrors real WWR markup: the description lives in .job_description and the
sidebar renders label/value pairs as <div class="job_detail"><span>label</span>
<span>value</span></div>. Keyed by the URL slug (the WWR job id).
"""
from __future__ import annotations

_DETAIL_FIXTURES: dict[str, str] = {
    "senior-frontend-developer": """<!DOCTYPE html>
<html>
<body>
  <div class="job_description">
    BrightHire is hiring a Senior Frontend Developer (remote, US). Build our
    design system and customer web app using React, TypeScript, and CSS.
  </div>
  <div class="job_detail"><span>Job type</span><span>Full Time</span></div>
  <div class="job_detail"><span>Compensation</span><span>$150,000 - $180,000 / year</span></div>
  <div class="job_detail"><span>Category</span><span>Frontend</span></div>
</body>
</html>""",
    "backend-developer": """<!DOCTYPE html>
<html>
<body>
  <div class="job_description">
    Northwind Labs is looking for a Backend Developer (remote, US). Design
    high-throughput APIs with Python, PostgreSQL, and AWS.
  </div>
  <div class="job_detail"><span>Job type</span><span>Full Time</span></div>
  <div class="job_detail"><span>Category</span><span>Backend</span></div>
</body>
</html>""",
    "devops-engineer": """<!DOCTYPE html>
<html>
<body>
  <div class="job_description">
    Example AI needs a DevOps Engineer (remote, US) to run Kubernetes
    clusters and CI/CD pipelines with Terraform and AWS.
  </div>
  <div class="job_detail"><span>Job type</span><span>Full Time</span></div>
  <div class="job_detail"><span>Category</span><span>DevOps</span></div>
</body>
</html>""",
    "data-engineer": """<!DOCTYPE html>
<html>
<body>
  <div class="job_description">
    Atlas Data is hiring a Data Engineer (remote, US). Build data pipelines,
    dbt models, and analytics infrastructure on Snowflake.
  </div>
  <div class="job_detail"><span>Job type</span><span>Full Time</span></div>
  <div class="job_detail"><span>Compensation</span><span>$130,000 - $160,000 / year</span></div>
</body>
</html>""",
    "cloud-engineer": """<!DOCTYPE html>
<html>
<body>
  <div class="job_description">
    Summit Cloud seeks a Cloud Engineer (remote, US) to automate AWS
    infrastructure, IAM, and observability.
  </div>
  <div class="job_detail"><span>Job type</span><span>Contract</span></div>
</body>
</html>""",
    "senior-software-engineer": """<!DOCTYPE html>
<html>
<body>
  <div class="job_description">
    Polaris Health hires a Senior Software Engineer anywhere in the world.
    Full-stack development with Node.js, React, and Postgres.
  </div>
  <div class="job_detail"><span>Job type</span><span>Full Time</span></div>
</body>
</html>""",
    "staff-software-engineer": """<!DOCTYPE html>
<html>
<body>
  <div class="job_description">
    Example AI is looking for a Staff Software Engineer (remote, US) to
    lead architecture across our platform teams.
  </div>
  <div class="job_detail"><span>Job type</span><span>Full Time</span></div>
</body>
</html>""",
}

_DEFAULT_DETAIL = """<!DOCTYPE html>
<html>
<body>
  <div class="job_description">
    Remote job posting. Responsibilities and requirements are described in
    the full job description on the company careers page.
  </div>
  <div class="job_detail"><span>Job type</span><span>Full Time</span></div>
</body>
</html>"""


def get_wwr_detail_html_for_url(url: str) -> str:
    """Return synthetic detail HTML matching the slug extracted from the URL."""
    for slug, html in _DETAIL_FIXTURES.items():
        if f"/{slug}" in url:
            return html
    return _DEFAULT_DETAIL