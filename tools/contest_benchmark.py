"""Contest finalization benchmark.

Drives the real six-source fixture pipeline (same construction as `run.py
demo --source all`), then produces: dedupe decision breakdown, data quality
scorecard over the final unique set, provenance audit, export integrity
checks, and a GenAI JSONL audit. Writes `output/benchmark/report.json` and
a human-readable report.

Execution mode is FIXTURE everywhere; no live access is claimed.
"""
from __future__ import annotations

import asyncio
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import load_config
from app.models.job import Job
from app.pipeline.dedupe import DuplicateDetector, canonicalize_url
from app.pipeline.validate import calculate_quality_metrics, validate_job
from run import SmartFakeFetcher, load_selectors, validate_export_files

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "benchmark"

SOURCES = [
    ("linkedin", "LinkedinJobsSource", "LinkedInSettings", "linkedin"),
    ("mycareersfuture", "MyCareersFutureJobsSource", "MyCareersFutureSettings", "mycareersfuture"),
    ("jobstreet", "JobStreetJobsSource", "JobStreetSettings", "jobstreet"),
    ("seek", "SeekJobsSource", "SeekSettings", "seek"),
    ("naukri", "NaukriJobsSource", "NaukriSettings", "naukri"),
    ("weworkremotely", "WWRJobsSource", "WWRSettings", "weworkremotely"),
]


def _build_source(config, sid: str):
    from app.core.config import RateLimitConfig

    entry = config.sources.sources[sid]
    fixture_path = ROOT / "tests" / "fixtures" / sid / "jobs_page.html"
    html = fixture_path.read_text(encoding="utf-8")
    settings_dict = entry.config.copy() if entry.config else {}
    settings_dict["description"] = {"mode": "card"}
    fast_rate = RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0, concurrency=1, max_retries=0)

    if sid == "naukri":
        from app.sources.naukri import NaukriJobsSource, NaukriSettings
        return NaukriJobsSource(NaukriSettings.model_validate(settings_dict), load_selectors("naukri"), rate_limit=fast_rate, max_jobs_per_query=20, max_pages=1, fetcher=SmartFakeFetcher(html, source_id="naukri"))
    if sid == "seek":
        from app.sources.seek import SeekJobsSource, SeekSettings
        return SeekJobsSource(SeekSettings.model_validate(settings_dict), load_selectors("seek"), rate_limit=fast_rate, max_jobs_per_query=20, max_pages=1, fetcher=SmartFakeFetcher(html, source_id="seek"))
    if sid == "jobstreet":
        from app.sources.jobstreet import JobStreetJobsSource, JobStreetSettings
        return JobStreetJobsSource(JobStreetSettings.model_validate(settings_dict), load_selectors("jobstreet"), rate_limit=fast_rate, max_jobs_per_query=20, max_pages=1, fetcher=SmartFakeFetcher(html, source_id="jobstreet"))
    if sid == "mycareersfuture":
        from app.sources.mycareersfuture import MyCareersFutureJobsSource, MyCareersFutureSettings
        return MyCareersFutureJobsSource(MyCareersFutureSettings.model_validate(settings_dict), load_selectors("mycareersfuture"), rate_limit=fast_rate, max_jobs_per_query=20, max_pages=1, fetcher=SmartFakeFetcher(html, source_id="mycareersfuture"))
    if sid == "weworkremotely":
        from app.sources.weworkremotely import WWRJobsSource, WWRSettings
        return WWRJobsSource(WWRSettings.model_validate(settings_dict), load_selectors("weworkremotely"), rate_limit=fast_rate, max_jobs_per_query=20, max_pages=1, fetcher=SmartFakeFetcher(html, source_id="weworkremotely"))
    from app.sources.linkedin import LinkedInJobsSource, LinkedInSettings
    return LinkedInJobsSource(LinkedInSettings.model_validate(settings_dict), load_selectors("linkedin"), rate_limit=fast_rate, max_jobs_per_query=20, max_pages=1, fetcher=SmartFakeFetcher(html, source_id="linkedin"))


async def run_sources(config):
    from app.pipeline.controller import run_collection

    runs = {}
    for sid, *_ in SOURCES:
        entry = config.sources.sources[sid]
        if not entry.enabled and sid not in ("mycareersfuture", "jobstreet", "seek", "naukri"):
            continue
        source = _build_source(config, sid)
        loc = (entry.config or {}).get("location", {}).get("country") or "Singapore"
        run = await run_collection(config, source, query={"keywords": None, "location": loc, "limit": 20}, output_dir=OUT / sid, execution_mode="fixture")
        runs[sid] = run
    return runs


def load_run_jobs(sid: str) -> list[Job]:
    json_file = OUT / sid / "jobs.json"
    data = json.loads(json_file.read_text(encoding="utf-8"))
    return [Job.model_validate(j) for j in data]


def audit_quality(jobs: list[Job]) -> dict:
    metrics = calculate_quality_metrics(jobs)
    issue_count = 0
    url_ok = sum(1 for j in jobs if not [i for i in validate_job(j) if i.code in ("missing", "invalid_url")])
    for j in jobs:
        issue_count += len(validate_job(j))
    metrics["validation_issues_total"] = issue_count
    metrics["records_without_required_issues"] = url_ok
    return metrics


def audit_genai_jsonl(path: Path) -> dict:
    lines = path.read_text(encoding="utf-8").splitlines()
    errors = []
    records = 0
    text_ok = 0
    provenance_ok = 0
    for ln, line in enumerate(lines, start=1):
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"line {ln}: {exc}")
            continue
        records += 1
        if not isinstance(obj, dict):
            errors.append(f"line {ln}: not an object")
            continue
        missing = [f for f in ("job_id", "job_title", "company", "location", "source", "url", "skills", "description_snippet", "data_quality_score") if f not in obj]
        if missing:
            errors.append(f"line {ln}: missing {missing}")
        if obj.get("source"):
            provenance_ok += 1
        if obj.get("text") and obj["text"].endswith(".") and "Skills:" in obj["text"]:
            text_ok += 1
    return {"lines": len(lines), "records": records, "provenance_ok": provenance_ok, "text_ok": text_ok, "errors": errors[:10], "error_count": len(errors)}


def audit_exports(runs: dict) -> dict:
    results = {}
    for sid, run in runs.items():
        d = OUT / sid
        ok = validate_export_files(d, expected_records=run.final_records)
        manifest = json.loads((d / "run_manifest.json").read_text(encoding="utf-8"))
        results[sid] = {
            "files_ok": ok,
            "expected_records": run.final_records,
            "manifest_run_id_matches": manifest.get("run_id") == run.run_id,
            "manifest_status": manifest.get("status"),
            "manifest_execution_mode": manifest.get("execution_mode"),
        }
    return results


def find_examples(unique: list[Job]) -> dict:
    merged = [j for j in unique if (j.duplicate_source_count or 1) > 1]
    three_way = [j for j in merged if (j.duplicate_source_count or 1) >= 3]
    example_a = merged[0] if merged else None
    example_c = three_way[0] if three_way else None

    example_b = None
    for i, a in enumerate(unique):
        for b in unique[i + 1:]:
            same_company = a.company and b.company and a.company.casefold() == b.company.casefold()
            similar_title = a.job_title and b.job_title and (a.job_title.casefold() in b.job_title.casefold() or b.job_title.casefold() in a.job_title.casefold())
            if same_company and similar_title and a.job_id != b.job_id and (a.duplicate_source_count or 1) == 1 and (b.duplicate_source_count or 1) == 1:
                example_b = {"first": a, "second": b}
                break
        if example_b:
            break
    return {"example_a": example_a, "example_b": example_b, "example_c": example_c}


def summarize_job(job: Job) -> dict:
    return {
        "job_id": job.job_id,
        "title": job.job_title,
        "company": job.company,
        "location": job.location,
        "sources": list(job.sources),
        "source_urls": list(job.source_urls),
        "source_job_ids": list(job.source_job_ids),
        "duplicate_source_count": job.duplicate_source_count,
        "url": job.url,
        "quality_score": job.data_quality_score,
    }


def main() -> int:
    config = load_config("config")
    runs = asyncio.run(run_sources(config))

    all_jobs: list[Job] = []
    per_source = {}
    for sid, *_ in SOURCES:
        if sid not in runs:
            continue
        jobs = load_run_jobs(sid)
        per_source[sid] = jobs
        all_jobs.extend(jobs)

    detector = DuplicateDetector(debug=True)
    unique_jobs: list[Job] = []
    for j in all_jobs:
        if not detector.check(j).duplicate:
            unique_jobs.append(j)

    decisions = {}
    for _, reason in detector.decisions:
        decisions[reason] = decisions.get(reason, 0) + 1

    quality = audit_quality(unique_jobs)
    genai = audit_genai_jsonl(OUT / "combined" / "jobs.jsonl") if (OUT / "combined" / "jobs.jsonl").exists() else {"note": "combined export not yet written"}
    export_audit = audit_exports(runs)
    examples = find_examples(unique_jobs)

    from app.pipeline.export import export_all, export_manifest
    from app.models.run import RunRecord
    from uuid import uuid4

    combined_dir = OUT / "combined"
    combined_dir.mkdir(parents=True, exist_ok=True)
    export_all(unique_jobs, combined_dir)
    manifest = RunRecord(
        run_id=uuid4().hex[:12],
        source="all",
        location="Singapore + Australia + India + US Remote",
        execution_mode="fixture",
        mode="card",
        status="success",
        discovered=len(all_jobs),
        normalized=len(all_jobs),
        duplicates=len(all_jobs) - len(unique_jobs),
        final_records=len(unique_jobs),
        cards_discovered=len(all_jobs),
    )
    export_manifest(manifest.model_dump(mode="json"), combined_dir / "run_manifest.json")
    genai = audit_genai_jsonl(combined_dir / "jobs.jsonl")

    provenance_audit = {
        "merged_records": sum(1 for j in unique_jobs if (j.duplicate_source_count or 1) > 1),
        "provenance_loss": [],
    }
    for j in unique_jobs:
        if j.sources and j.source_urls:
            if j.url and j.url not in j.source_urls:
                provenance_audit["provenance_loss"].append(j.job_id)
    provenance_audit["records_with_url_not_in_source_urls"] = len(provenance_audit["provenance_loss"])

    report = {
        "execution_mode": "fixture",
        "runs": {sid: {"discovered": r.discovered, "final_records": r.final_records, "status": r.status, "run_id": r.run_id} for sid, r in runs.items()},
        "dedupe": {
            "discovered_records": len(all_jobs),
            "duplicate_url": decisions.get("duplicate_url", 0),
            "duplicate_source_id": decisions.get("duplicate_source_id", 0),
            "duplicate_fingerprint": decisions.get("duplicate_fingerprint", 0),
            "duplicate_similarity": decisions.get("duplicate_similarity", 0),
            "accepted": decisions.get("accepted", 0),
            "final_unique_records": len(unique_jobs),
        },
        "quality": quality,
        "genai_jsonl": genai,
        "export_integrity": export_audit,
        "provenance": provenance_audit,
        "examples": {
            "example_a": summarize_job(examples["example_a"]) if examples["example_a"] else None,
            "example_b": {"first": summarize_job(examples["example_b"]["first"]), "second": summarize_job(examples["example_b"]["second"])} if examples["example_b"] else None,
            "example_c": summarize_job(examples["example_c"]) if examples["example_c"] else None,
        },
    }

    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print("CONTEST BENCHMARK (execution mode: FIXTURE)")
    print("=" * 60)
    print(f"{'SOURCE':<18}{'DISCOVERED':<12}{'FINAL':<8}{'STATUS'}")
    for sid, r in runs.items():
        print(f"{sid:<18}{r.discovered:<12}{r.final_records:<8}{r.status}")
    print()
    print("DEDUPE DECISION BREAKDOWN")
    print("-" * 60)
    for key in ("accepted", "duplicate_url", "duplicate_source_id", "duplicate_fingerprint", "duplicate_similarity"):
        print(f"{key:<26}{decisions.get(key, 0)}")
    print(f"{'total':<26}{len(all_jobs)}")
    print()
    print("DATA QUALITY (final unique set)")
    print("-" * 60)
    for key in ("total_records", "required_completeness_pct", "descriptions_pct", "skills_coverage_pct", "valid_urls_pct", "valid_dates_pct", "unique_urls_pct", "duplicate_rate_pct", "it_relevance_pct", "avg_quality_score"):
        print(f"{key:<28}{quality.get(key)}")
    print()
    print("EXPORT INTEGRITY")
    print("-" * 60)
    for sid, res in export_audit.items():
        print(f"{sid:<18}files_ok={res['files_ok']} manifest_status={res['manifest_status']} mode={res['manifest_execution_mode']} run_id_match={res['manifest_run_id_matches']}")
    combined_ok = validate_export_files(combined_dir, expected_records=len(unique_jobs))
    print(f"{'combined':<18}files_ok={combined_ok} records={len(unique_jobs)}")
    print()
    print("GENAI JSONL AUDIT (combined)")
    print("-" * 60)
    print(f"lines={genai['lines']} records={genai['records']} provenance_ok={genai['provenance_ok']} text_ok={genai['text_ok']} errors={genai['error_count']}")
    print()
    print("PROVENANCE AUDIT")
    print("-" * 60)
    print(f"merged_records={provenance_audit['merged_records']} url_missing_from_source_urls={provenance_audit['records_with_url_not_in_source_urls']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())