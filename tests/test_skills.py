"""Tests for Stage C.9 deterministic skill extraction, normalization, and quality metrics."""
from __future__ import annotations

import json
from app.pipeline.export import export_json, export_jsonl, build_text
from app.pipeline.normalize import normalize_job
from app.pipeline.skills import SkillExtractor
from app.pipeline.validate import calculate_quality_metrics


def test_case_insensitive_matching_and_normalization():
    extractor = SkillExtractor()
    skills = extractor.extract_skills(description="We build services in python, aws, and DOCKER with POSTGRESQL.")
    assert skills == ["Python", "AWS", "Docker", "PostgreSQL"]


def test_alias_normalization():
    extractor = SkillExtractor()
    skills = extractor.extract_skills(description="Using Postgres, Golang, K8s, Dotnet, and JS.")
    assert "PostgreSQL" in skills
    assert "Go" in skills
    assert "Kubernetes" in skills
    assert ".NET" in skills
    assert "JavaScript" in skills


def test_duplicate_skill_removal():
    extractor = SkillExtractor()
    # Duplicate explicit and description skills
    skills = extractor.extract_skills(
        description="Python developer working with python and PYTHON on Python apps.",
        explicit_skills=["Python", "python", "AWS"],
    )
    assert skills == ["Python", "AWS"]


def test_preserve_explicit_source_skills_first():
    extractor = SkillExtractor()
    skills = extractor.extract_skills(
        description="Experience with Go, PostgreSQL, and Docker.",
        explicit_skills=["Python", "AWS"],
    )
    # Explicit skills come first, followed by new description skills
    assert skills == ["Python", "AWS", "Go", "PostgreSQL", "Docker"]


def test_false_positive_protection():
    extractor = SkillExtractor()
    # Words containing AI, Go, C, etc. as substrings should NOT trigger skill matches
    text = "PAID VACATION with TRAIN ride and MAIN office going to Mongo category."
    skills = extractor.extract_skills(description=text)
    assert "AI" not in skills
    assert "Go" not in skills
    assert "C" not in skills
    assert "C++" not in skills


def test_empty_skills_behavior():
    extractor = SkillExtractor()
    skills = extractor.extract_skills(description="We offer competitive salary and generous benefits for account managers.")
    assert skills == []


def test_normalize_job_with_skill_extraction():
    raw = {
        "source_job_id": "123",
        "title": "Software Engineer",
        "company": "Acme",
        "location": "Singapore",
        "url": "https://example.com/job/123",
        "description_snippet": "Seeking engineer skilled in Python, AWS, Docker, and PostgreSQL.",
        "skills": ["Python"],
    }
    job = normalize_job(raw, source="linkedin")
    assert job.skills == ["Python", "AWS", "Docker", "PostgreSQL"]


def test_json_and_jsonl_serialization(tmp_path):
    job = normalize_job({
        "source_job_id": "1",
        "title": "Software Engineer",
        "company": "Acme",
        "location": "Singapore",
        "url": "https://example.com/job/1",
        "description_snippet": "Seeking engineer skilled in Python, AWS, and Docker.",
    }, source="linkedin")

    json_path = export_json([job], tmp_path / "jobs.json")
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert data[0]["skills"] == ["Python", "AWS", "Docker"]

    jsonl_path = export_jsonl([job], tmp_path / "jobs.jsonl")
    lines = jsonl_path.read_text(encoding="utf-8").strip().split("\n")
    row = json.loads(lines[0])
    assert row["skills"] == ["Python", "AWS", "Docker"]
    assert "Skills: Python, AWS, Docker" in row["text"]


def test_skills_coverage_metric():
    job1 = normalize_job({
        "source_job_id": "1", "title": "Dev", "company": "Co", "location": "SG",
        "url": "https://ex.com/1", "description_snippet": "Python, AWS",
    }, source="linkedin")
    job2 = normalize_job({
        "source_job_id": "2", "title": "Sales", "company": "Co", "location": "SG",
        "url": "https://ex.com/2", "description_snippet": "B2B Sales",
    }, source="linkedin")

    metrics = calculate_quality_metrics([job1, job2])
    assert metrics["skills_coverage_pct"] == 50.0
