"""Synthetic detail page HTML fixtures for MyCareersFuture SG dataset (Stage D2)."""
from __future__ import annotations

_MCF_DETAIL_FIXTURES: dict[str, str] = {
    "MCF-5001": """<!DOCTYPE html>
<html>
<body>
  <div data-testid="job-description" class="job-description">
    GovTech Singapore is hiring a Software Engineer. You will engineer microservices, cloud infrastructure, and enterprise web applications using Python, AWS, and Docker.
  </div>
  <span data-testid="employment-type">Full-time</span>
  <span data-testid="workplace-type">Hybrid</span>
  <span data-testid="salary">SGD 6,000 - 9,000</span>
</body>
</html>""",
    "MCF-5002": """<!DOCTYPE html>
<html>
<body>
  <div data-testid="job-description" class="job-description">
    DBS Bank SG is hiring a Backend Developer in Singapore. Design mission-critical banking APIs, PostgreSQL database architecture, and Kubernetes microservices using Go and Python.
  </div>
  <span data-testid="employment-type">Full-time</span>
  <span data-testid="workplace-type">On-site</span>
  <span data-testid="salary">SGD 7,000 - 10,000</span>
</body>
</html>""",
    "MCF-5003": """<!DOCTYPE html>
<html>
<body>
  <div data-testid="job-description" class="job-description">
    Grab Singapore is seeking a Data Engineer. Build real-time streaming architectures, automated ETL pipelines, and big data analytical systems using Python, Spark, PostgreSQL, and AWS.
  </div>
  <span data-testid="employment-type">Contract</span>
  <span data-testid="workplace-type">Remote</span>
  <span data-testid="salary">SGD 8,000 - 12,000</span>
</body>
</html>""",
    "MCF-5004": """<!DOCTYPE html>
<html>
<body>
  <div data-testid="job-description" class="job-description">
    Sea Group SG is seeking a DevOps Engineer. Lead cloud infrastructure automation, security compliance, container orchestration, and CI/CD pipelines using AWS, Terraform, and Kubernetes.
  </div>
  <span data-testid="employment-type">Full-time</span>
  <span data-testid="workplace-type">Hybrid</span>
  <span data-testid="salary">SGD 6,500 - 9,500</span>
</body>
</html>""",
    "MCF-5005": """<!DOCTYPE html>
<html>
<body>
  <div data-testid="job-description" class="job-description">
    Retail SG is seeking a Sales Manager in Singapore to drive retail store sales targets and customer relations.
  </div>
  <span data-testid="employment-type">Full-time</span>
  <span data-testid="workplace-type">On-site</span>
</body>
</html>""",
    "MCF-5006": """<!DOCTYPE html>
<html>
<body>
  <div data-testid="job-description" class="job-description">
    SkyTech SG is looking for a Cloud Architect to design multi-cloud solutions using Azure, Terraform, and Kubernetes.
  </div>
  <span data-testid="employment-type">Full-time</span>
  <span data-testid="workplace-type">Hybrid</span>
</body>
</html>""",
}

_DEFAULT_MCF_DETAIL = """<!DOCTYPE html>
<html>
<body>
  <div data-testid="job-description" class="job-description">
    Detailed job description for MyCareersFuture position in Singapore technology sector.
  </div>
  <span data-testid="employment-type">Full-time</span>
  <span data-testid="workplace-type">Hybrid</span>
</body>
</html>"""


def get_mcf_detail_html_for_url(url: str) -> str:
    """Return synthetic detail HTML matching the job ID extracted from the URL."""
    for job_id, html in _MCF_DETAIL_FIXTURES.items():
        if job_id.lower() in url.lower() or f"/job/{job_id.lower()}" in url.lower():
            return html
    return _DEFAULT_MCF_DETAIL
