"""CSV / JSON / JSONL export (PRD sections 24-25).

JSONL is the GenAI ingestion representation: UTF-8, deterministic, valid
JSON, one job per line, null for unavailable data. The optional derived
`text` field (PRD 25) is generated at export time only and never touches
the canonical schema.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from app.models.job import Job

CSV_COLUMNS = [
    "job_id", "source", "execution_mode", "job_title", "company", "location", "description_snippet",
    "post_date", "employment_type", "workplace_type", "remote_scope", "salary_min", "salary_max",
    "salary_currency", "skills", "url", "scraped_at", "category", "data_quality_score",
]


def build_text(job: Job) -> str:
    """Derived embedding-friendly line (PRD 25): title. company. location. snippet. Skills: ..."""
    parts = [job.job_title, job.company, job.location]
    if job.description_snippet:
        parts.append(job.description_snippet)
    if job.skills:
        parts.append("Skills: " + ", ".join(job.skills))
    return ". ".join(parts) + "."


def _dump(job: Job) -> dict:
    return job.model_dump(mode="json")


def export_csv(jobs: list[Job], path: Path) -> Path:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for job in jobs:
            row = _dump(job)
            row["skills"] = "|".join(job.skills)
            writer.writerow({col: row.get(col, "") for col in CSV_COLUMNS})
    return path


def export_json(jobs: list[Job], path: Path) -> Path:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump([_dump(j) for j in jobs], fh, ensure_ascii=False, indent=2)
    return path


def export_jsonl(jobs: list[Job], path: Path, *, include_text: bool = True) -> Path:
    with open(path, "w", encoding="utf-8") as fh:
        for job in jobs:
            record = _dump(job)
            if include_text:
                record["text"] = build_text(job)
            fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    return path


def export_manifest(manifest_data: dict, path: Path) -> Path:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(manifest_data, fh, ensure_ascii=False, indent=2)
    return path


def export_all(jobs: list[Job], output_dir: str | Path, prefix: str = "jobs", *, include_text: bool = True) -> dict[str, Path]:
    """Write all three formats; returns {format: path}. Deterministic ordering."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    ordered = sorted(jobs, key=lambda j: j.job_id or j.url)
    return {
        "csv": export_csv(ordered, out / f"{prefix}.csv"),
        "json": export_json(ordered, out / f"{prefix}.json"),
        "jsonl": export_jsonl(ordered, out / f"{prefix}.jsonl", include_text=include_text),
    }