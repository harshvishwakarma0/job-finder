"""Synthetic detail page HTML fixtures for LinkedIn showcase dataset (Stage C.8)."""
from __future__ import annotations

_DETAIL_FIXTURES: dict[str, str] = {
    "4001": """<!DOCTYPE html>
<html>
<body>
  <div class="show-more-less-html">
    Example Pte Ltd is seeking a Software Engineer in Singapore. You will design, build, and maintain high-performance web applications, backend microservices, and cloud infrastructure using Python, AWS, and Docker.
  </div>
  <span data-testid="job-details-employment-type">Full-time</span>
  <span data-testid="job-details-workplace-type">Hybrid</span>
</body>
</html>""",
    "4002": """<!DOCTYPE html>
<html>
<body>
  <div class="show-more-less-html">
    Acme Systems Pte Ltd is hiring a Backend Developer in Singapore. Responsible for engineering scalable API services, PostgreSQL database schema designs, and Kubernetes deployments with Go and Python.
  </div>
  <span data-testid="job-details-employment-type">Full-time</span>
  <span data-testid="job-details-workplace-type">On-site</span>
</body>
</html>""",
    "4003": """<!DOCTYPE html>
<html>
<body>
  <div class="show-more-less-html">
    Hidden Co is looking for a Frontend Developer in Singapore. Develop pixel-perfect responsive user interfaces, design systems, and frontend state management using React, TypeScript, and Tailwind CSS.
  </div>
  <span data-testid="job-details-employment-type">Contract</span>
  <span data-testid="job-details-workplace-type">Hybrid</span>
</body>
</html>""",
    "4006": """<!DOCTYPE html>
<html>
<body>
  <div class="show-more-less-html">
    TechCorp SG is looking for a Full Stack Developer in Singapore. Lead end-to-end full stack web architecture, GraphQL/REST API design, and cloud deployments with Next.js, React, Node.js, and PostgreSQL.
  </div>
  <span data-testid="job-details-employment-type">Full-time</span>
  <span data-testid="job-details-workplace-type">Remote</span>
</body>
</html>""",
    "4007": """<!DOCTYPE html>
<html>
<body>
  <div class="show-more-less-html">
    Analytics AI is hiring a Data Engineer in Singapore. Architect scalable data pipelines, automated ETL workflows, and real-time data streaming architectures using Python, Spark, PostgreSQL, and AWS.
  </div>
  <span data-testid="job-details-employment-type">Contract</span>
  <span data-testid="job-details-workplace-type">Remote</span>
</body>
</html>""",
    "4008": """<!DOCTYPE html>
<html>
<body>
  <div class="show-more-less-html">
    SkyNet Systems is seeking a Cloud Engineer in Singapore. Manage cloud infrastructure automation, security compliance, container orchestration, and CI/CD pipelines using AWS, Terraform, and Kubernetes.
  </div>
  <span data-testid="job-details-employment-type">Full-time</span>
  <span data-testid="job-details-workplace-type">On-site</span>
</body>
</html>""",
    "4009": """<!DOCTYPE html>
<html>
<body>
  <div class="show-more-less-html">
    TechSales Pte Ltd is seeking a Sales Executive in Singapore to drive enterprise B2B sales pipelines and client relationship management.
  </div>
  <span data-testid="job-details-employment-type">Full-time</span>
  <span data-testid="job-details-workplace-type">On-site</span>
</body>
</html>""",
}

_DEFAULT_DETAIL = """<!DOCTYPE html>
<html>
<body>
  <div class="show-more-less-html">
    Detailed job description and responsibilities for this role in Singapore technology sector.
  </div>
  <span data-testid="job-details-employment-type">Full-time</span>
  <span data-testid="job-details-workplace-type">Hybrid</span>
</body>
</html>"""


def get_detail_html_for_url(url: str) -> str:
    """Return synthetic detail HTML matching the job ID extracted from the URL."""
    for job_id, html in _DETAIL_FIXTURES.items():
        if f"/view/{job_id}" in url or f"/{job_id}/" in url:
            return html
    return _DEFAULT_DETAIL
