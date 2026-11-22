import csv
import json

from app.pipeline.export import (
    build_text,
    export_all,
    export_csv,
    export_json,
    export_jsonl,
)
from app.pipeline.normalize import normalize_job


def _jobs():
    return [
        normalize_job({
            "source_job_id": "1", "title": "Software Engineer", "company": "Acme",
            "location": "Singapore", "description_snippet": "Build things.",
            "raw_post_date": "2026-08-10", "url": "https://x.io/job/1", "skills": ["Python", "AWS"],
            "scraped_at": "2026-08-12T00:00:00Z",
        }, source="linkedin"),
        normalize_job({
            "source_job_id": "2", "title": "Data Engineer", "company": "DataCo",
            "location": "Singapore, Singapore", "url": "https://x.io/job/2",
            "scraped_at": "2026-08-12T00:00:00Z",
        }, source="linkedin"),
    ]


def test_build_text():
    jobs = _jobs()
    text = build_text(jobs[0])
    assert text.startswith("Software Engineer. Acme. Singapore.")
    assert "Skills: Python, AWS" in text
    assert build_text(jobs[1]).endswith(".")


def test_export_csv(tmp_path):
    path = export_csv(_jobs(), tmp_path / "jobs.csv")
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    assert len(rows) == 2
    assert rows[0]["job_id"] == "linkedin:1"
    assert rows[0]["skills"] == "Python|AWS"
    assert rows[0]["post_date"] != ""  # date serialized


def test_export_json(tmp_path):
    path = export_json(_jobs(), tmp_path / "jobs.json")
    data = json.load(open(path, encoding="utf-8"))
    assert isinstance(data, list)
    assert data[0]["job_id"] == "linkedin:1"
    assert data[0]["salary_min"] is None  # null, never fabricated


def test_export_jsonl_empty_optional_fields_are_null(tmp_path):
    path = export_jsonl(_jobs(), tmp_path / "jobs.jsonl")
    lines = path.read_text(encoding="utf-8").strip().split("\n")
    assert len(lines) == 2
    first = json.loads(lines[0])
    assert "text" in first
    assert "salary_min" in first and first["salary_min"] is None
    assert "post_date" in first


def test_export_jsonl_text_optional_and_deterministic(tmp_path):
    jobs = sorted(_jobs(), key=lambda j: j.job_id or "")
    path_a = export_jsonl(jobs, tmp_path / "a.jsonl", include_text=False)
    path_b = export_jsonl(jobs, tmp_path / "b.jsonl", include_text=False)
    assert path_a.read_text(encoding="utf-8") == path_b.read_text(encoding="utf-8")
    assert "text" not in json.loads(path_a.read_text(encoding="utf-8").split("\n")[0])


def test_export_all_writes_three_files(tmp_path):
    paths = export_all(_jobs(), tmp_path, prefix="jobs")
    assert set(paths) == {"csv", "json", "jsonl"}
    for path in paths.values():
        assert path.exists()
    assert (tmp_path / "jobs.csv").exists()