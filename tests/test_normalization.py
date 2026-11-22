from datetime import date

import pytest

from app.models.job import Job
from app.pipeline.normalize import (
    clean_text,
    make_job_id,
    normalize_job,
    parse_location,
    parse_post_date,
    parse_salary,
)


class TestCleanText:
    def test_collapses_whitespace(self):
        assert clean_text("  Software   Engineer  ") == "Software Engineer"

    def test_placeholder_to_none(self):
        assert clean_text(" n/a ") is None
        assert clean_text("None") is None
        assert clean_text("-") is None
        assert clean_text("") is None

    def test_none_stays_none(self):
        assert clean_text(None) is None


class TestParsePostDate:
    def test_iso(self):
        assert parse_post_date("2026-08-12") == (date(2026, 8, 12), "2026-08-12")

    def test_relative_days(self):
        assert parse_post_date("2 days ago", reference=date(2026, 8, 12))[0] == date(2026, 8, 10)

    def test_posted_prefix_and_capitalization(self):
        assert parse_post_date("Posted 1 week ago", reference=date(2026, 8, 12))[0] == date(2026, 8, 5)

    def test_today_and_yesterday(self):
        ref = date(2026, 8, 12)
        assert parse_post_date("Today", reference=ref)[0] == ref
        assert parse_post_date("yesterday", reference=ref)[0] == date(2026, 8, 11)

    def test_month(self):
        assert parse_post_date("1 month ago", reference=date(2026, 8, 12))[0] == date(2026, 7, 13)

    def test_compact_relative(self):
        ref = date(2026, 8, 12)
        assert parse_post_date("2d ago", reference=ref)[0] == date(2026, 8, 10)
        assert parse_post_date("7d ago", reference=ref)[0] == date(2026, 8, 5)
        assert parse_post_date("1w ago", reference=ref)[0] == date(2026, 8, 5)
        assert parse_post_date("3h ago", reference=ref)[0] == ref

    def test_unparseable_returns_none_with_raw(self):
        assert parse_post_date("whenever") == (None, "whenever")

    def test_none(self):
        assert parse_post_date(None) == (None, None)


class TestParseLocation:
    def test_single_country(self):
        loc = parse_location("Singapore")
        assert loc.country == "Singapore"
        assert loc.city is None

    def test_city_and_country(self):
        loc = parse_location("Kuala Lumpur, Malaysia")
        assert loc.country == "Malaysia"
        assert loc.city == "Kuala Lumpur"

    def test_city_state_country(self):
        loc = parse_location("New York, NY, United States")
        assert loc.country == "United States"
        assert loc.city == "New York"
        assert loc.state == "NY"

    def test_workplace_suffix_stripped(self):
        loc = parse_location("Singapore (Hybrid)")
        assert loc.country == "Singapore"

    def test_unknown_locale_not_guessed(self):
        loc = parse_location("Atlantis")
        assert loc.country is None
        assert loc.city == "Atlantis"

    def test_remote_noise_ignored(self):
        loc = parse_location("Remote, Singapore")
        assert loc.country == "Singapore"
        assert loc.city is None


class TestParseSalary:
    def test_range_with_currency(self):
        assert parse_salary("SGD 5,000 - 7,000 / month") == (5000, 7000, "SGD", "SGD 5,000 - 7,000 / month")

    def test_symbol_currency(self):
        assert parse_salary("₹10,00,000 – ₹12,00,000 per annum")[0:3] == (1000000, 1200000, "INR")

    def test_ambiguous_dollar_no_currency(self):
        assert parse_salary("$80k - $100k")[2] is None

    def test_single_value_no_range(self):
        assert parse_salary("Salary: SGD 6000") == (None, None, None, "Salary: SGD 6000")

    def test_none(self):
        assert parse_salary(None) == (None, None, None, None)


class TestNormalizeJob:
    def test_full_mapping(self):
        job = normalize_job({
            "source_job_id": "1001",
            "title": "  Software Engineer ",
            "company": "Example Pte Ltd",
            "location": "Singapore",
            "description_snippet": "Build  cloud  software.",
            "raw_post_date": "2 days ago",
            "url": "https://www.linkedin.com/jobs/view/1001/?utm_source=x",
            "skills": ["Python", "python", "AWS"],
            "employment_type": "Full-time",
            "workplace_type": "Hybrid",
        }, source="linkedin")
        assert isinstance(job, Job)
        assert job.job_title == "Software Engineer"
        assert job.job_id == "linkedin:1001"
        assert job.canonical_url == "https://www.linkedin.com/jobs/view/1001"
        assert job.skills == ["Python", "AWS"]
        assert job.employment_type == "full-time"
        assert job.country == "Singapore"
        assert job.post_date is not None
        assert job.scraped_at is not None

    def test_missing_required_raises(self):
        with pytest.raises(ValueError, match="job_title"):
            normalize_job({"company": "X", "location": "SG", "url": "http://x.io"}, source="linkedin")

    def test_job_id_falls_back_to_url(self):
        job = normalize_job({
            "title": "Engineer", "company": "X", "location": "SG",
            "url": "https://x.io/job/9",
        }, source="jobstreet")
        assert job.job_id == "jobstreet:https://x.io/job/9"

    def test_post_date_string_parsed(self):
        job = normalize_job({
            "title": "Engineer", "company": "X", "location": "SG",
            "url": "https://x.io/job/1", "post_date": "2026-08-01",
        }, source="linkedin")
        assert job.post_date == date(2026, 8, 1)

    def test_make_job_id(self):
        assert make_job_id("linkedin", "7", "u") == "linkedin:7"
        assert make_job_id("seek", None, "https://s/j") == "seek:https://s/j"