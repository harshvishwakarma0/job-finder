"""Synthetic detail page HTML fixtures for Naukri India dataset (Stage D4B)."""
from __future__ import annotations

_NAUKRI_DETAIL_FIXTURES: dict[str, str] = {
    "NKR-1001": """<!DOCTYPE html>
<html>
<body>
  <section class="job-desc">
    ABC Technologies Pvt Ltd is seeking a Software Engineer in Bengaluru.
    Build scalable microservices using Python, AWS, Docker, and Kubernetes for the platform team.
  </section>
  <li class="emptype">Permanent</li>
  <li class="salary">INR 15,00,000 - 20,00,000 PA</li>
</body>
</html>""",
    "NKR-1002": """<!DOCTYPE html>
<html>
<body>
  <section class="job-desc">
    Infosys is hiring a Backend Developer in Pune.
    Work on enterprise systems using Java, Spring Boot, PostgreSQL, and Kubernetes.
  </section>
  <li class="emptype">Full Time</li>
  <li class="salary">INR 12,00,000 - 18,00,000 PA</li>
</body>
</html>""",
    "NKR-1003": """<!DOCTYPE html>
<html>
<body>
  <section class="job-desc">
    TCS Digital is hiring a Frontend Developer in Mumbai.
    Build modern React and TypeScript web applications for enterprise clients.
  </section>
  <li class="emptype">Full Time</li>
  <li class="salary">INR 10,00,000 - 16,00,000 PA</li>
</body>
</html>""",
    "NKR-1004": """<!DOCTYPE html>
<html>
<body>
  <section class="job-desc">
    Wipro is seeking a Data Engineer in Hyderabad.
    Build and scale PySpark data pipelines on AWS and Snowflake for analytics platform.
  </section>
  <li class="emptype">Full Time</li>
</body>
</html>""",
    "NKR-1005": """<!DOCTYPE html>
<html>
<body>
  <section class="job-desc">
    HCL Technologies is hiring a DevOps Engineer in Gurugram.
    Automate CI/CD pipelines using Jenkins, Terraform, Docker and AWS.
  </section>
  <li class="emptype">Full Time</li>
  <li class="salary">INR 14,00,000 - 22,00,000 PA</li>
</body>
</html>""",
    "NKR-1006": """<!DOCTYPE html>
<html>
<body>
  <section class="job-desc">
    Freshworks is hiring a Remote Software Engineer across India.
    Build scalable SaaS products using Python, Ruby on Rails, and React for global customers.
  </section>
  <li class="emptype">Full Time</li>
  <li class="salary">INR 18,00,000 - 28,00,000 PA</li>
</body>
</html>""",
    "NKR-1008": """<!DOCTYPE html>
<html>
<body>
  <section class="job-desc">
    Zoho Corporation in Chennai seeks a Cybersecurity Engineer.
    Work on application security, network protection and incident response using Python and security tooling.
  </section>
</body>
</html>""",
    "NKR-1009": """<!DOCTYPE html>
<html>
<body>
  <section class="job-desc">
    ABC Technologies Pvt Ltd is seeking a Software Engineer in Hyderabad (distinct from Bengaluru opening).
    Build backend APIs using Python and Django for the India R&D team.
  </section>
  <li class="emptype">Full Time</li>
  <li class="salary">INR 15,00,000 - 20,00,000 PA</li>
</body>
</html>""",
}

_DEFAULT_NAUKRI_DETAIL = """<!DOCTYPE html>
<html>
<body>
  <section class="job-desc">
    Detailed job description for Naukri India technology role.
  </section>
  <li class="emptype">Full Time</li>
</body>
</html>"""


def get_naukri_detail_html_for_url(url: str) -> str:
    """Return synthetic detail HTML matching the Naukri job ID extracted from the URL."""
    for job_id, html in _NAUKRI_DETAIL_FIXTURES.items():
        if job_id.lower() in url.lower():
            return html
    return _DEFAULT_NAUKRI_DETAIL
