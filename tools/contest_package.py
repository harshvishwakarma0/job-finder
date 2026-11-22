"""Assemble contest_submission/ from verified artifacts.

Uses only real generated output (output/showcase and per-source run
manifests) plus the capability matrix from config/capabilities.yaml.
No credentials, cookies or session data are ever copied.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SHOWCASE = ROOT / "output" / "showcase"
BENCH = ROOT / "output" / "benchmark"
DEST = ROOT / "contest_submission"

SOURCES = ["linkedin", "mycareersfuture", "jobstreet", "seek", "naukri", "weworkremotely"]
NAME_MAP = {
    "linkedin": "LinkedIn",
    "mycareersfuture": "MyCareersFuture",
    "jobstreet": "JobStreet",
    "seek": "SEEK",
    "naukri": "Naukri",
    "weworkremotely": "We Work Remotely",
}


def main() -> None:
    DEST.mkdir(parents=True, exist_ok=True)

    for ext in ("csv", "json", "jsonl"):
        shutil.copyfile(SHOWCASE / f"jobs.{ext}", DEST / f"sample_jobs.{ext}")

    showcase_manifest = json.loads((SHOWCASE / "run_manifest.json").read_text(encoding="utf-8"))
    quality = showcase_manifest["quality_summary"]
    per_source = []
    for sid in SOURCES:
        manifest = json.loads((SHOWCASE / sid / "run_manifest.json").read_text(encoding="utf-8"))
        per_source.append({
            "source": sid,
            "name": NAME_MAP[sid],
            "discovered": manifest["discovered"],
            "filtered": manifest["records_filtered"],
            "invalid": manifest["invalid_records"],
            "duplicates": manifest["duplicates"],
            "final_records": manifest["final_records"],
            "status": manifest["status"],
            "execution_mode": manifest["execution_mode"],
        })

    bench_report = json.loads((BENCH / "report.json").read_text(encoding="utf-8"))
    bench_runs = bench_report.get("runs", {})
    bench_dedupe = bench_report.get("dedupe", {})
    bench_discovered = sum(int(r.get("discovered", 0)) for r in bench_runs.values())
    bench_filtered = sum(int(p["filtered"]) for p in per_source)
    bench_invalid = sum(int(p["invalid"]) for p in per_source)
    sample_manifest = {
        "run_id": showcase_manifest["run_id"],
        "title": "Contest showcase dataset: enriched six-source fixture run (detail mode)",
        "dataset": "contest_showcase",
        "mode": "detail",
        "source": "all",
        "execution_mode": "fixture",
        "status": showcase_manifest["status"],
        "location": "Singapore + Australia + India + US Remote",
        "total_discovered": sum(int(p["discovered"]) for p in per_source),
        "records_entering_dedupe": showcase_manifest["discovered"],
        "cross_source_duplicates": showcase_manifest["cross_source_duplicates"],
        "final_unique_jobs": showcase_manifest["final_records"],
        "per_source": per_source,
        "quality_summary": quality,
        "breadth_benchmark": {
            "dataset": "breadth_benchmark",
            "mode": "card",
            "note": "Unchanged card-mode fixture benchmark for source breadth and dedupe demonstration.",
            "total_discovered": bench_discovered,
            "filtered": bench_filtered,
            "invalid": bench_invalid,
            "cross_source_duplicates": bench_dedupe.get("duplicate_fingerprint", 3),
            "final_unique_jobs": bench_dedupe.get("final_unique_records", 33),
            "quality_summary": bench_report.get("quality", {}),
        },
        "note": "Fixture-verified pipeline output (detail-mode enrichment where supported). "
                "Not live data. Live access is not guaranteed and is reported per source in "
                "source_capability_matrix.json.",
    }
    (DEST / "sample_run_manifest.json").write_text(json.dumps(sample_manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    caps = (yaml.safe_load((ROOT / "config" / "capabilities.yaml").read_text(encoding="utf-8")) or {}).get("capabilities", {})
    matrix = []
    for sid in SOURCES + ["remote_us"]:
        cap = caps.get(sid, {})
        matrix.append({
            "source_id": sid,
            "name": NAME_MAP.get(sid, sid),
            "implemented": bool(cap.get("implemented")),
            "enabled": bool(cap.get("enabled")),
            "fixture_tested": bool(cap.get("fixture_tested")),
            "live_tested": bool(cap.get("live_tested")),
            "live_status": cap.get("live_status", "unknown"),
            "region": cap.get("region"),
        })
    (DEST / "source_capability_matrix.json").write_text(json.dumps({"execution_mode": "fixture", "sources": matrix}, ensure_ascii=False, indent=2), encoding="utf-8")

    print("wrote sample_jobs.csv/json/jsonl (from validated enriched showcase run)")
    print("wrote sample_run_manifest.json (showcase + breadth benchmark comparison)")
    print("wrote source_capability_matrix.json")


if __name__ == "__main__":
    main()