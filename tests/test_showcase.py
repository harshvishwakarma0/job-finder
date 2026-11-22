"""Automated tests for Stage C.8 Contest Showcase execution, detail mode enrichment, export validation, and quality scorecard metrics."""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

import pytest

from run import cmd_showcase, validate_export_files


def test_showcase_execution_and_detail_mode(tmp_path):
    output_dir = tmp_path / "showcase"
    args = argparse.Namespace(
        config="config",
        output=str(output_dir),
        log_level="INFO",
    )

    exit_code = asyncio.run(cmd_showcase(args))
    assert exit_code == 0

    assert (output_dir / "jobs.csv").exists()
    assert (output_dir / "jobs.json").exists()
    assert (output_dir / "jobs.jsonl").exists()
    assert (output_dir / "run_manifest.json").exists()

    assert validate_export_files(output_dir, expected_records=6)

    manifest = json.loads((output_dir / "run_manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"].lower() == "success"
    assert manifest["execution_mode"] == "fixture"
    assert manifest["mode"] == "detail"
    assert manifest["final_records"] == 6

    qs = manifest["quality_summary"]
    assert qs["required_completeness_pct"] == 100.0
    assert qs["descriptions_pct"] == 100.0
    assert qs["valid_urls_pct"] == 100.0
    assert qs["valid_dates_pct"] == 100.0
    assert qs["skills_coverage_pct"] == 100.0
    assert qs["avg_quality_score"] == 1.0


def test_showcase_all_sources_enriched_dataset(tmp_path):
    """Multi-source enriched showcase: detail-mode enrichment + cross-source dedupe + combined exports."""
    output_dir = tmp_path / "showcase_all"
    args = argparse.Namespace(
        config="config",
        output=str(output_dir),
        log_level="INFO",
        source=["all"],
    )

    exit_code = asyncio.run(cmd_showcase(args))
    assert exit_code == 0

    for sid in ("linkedin", "mycareersfuture", "jobstreet", "seek", "naukri", "weworkremotely"):
        assert (output_dir / sid / "run_manifest.json").exists(), f"missing per-source run for {sid}"

    data = json.loads((output_dir / "jobs.json").read_text(encoding="utf-8"))
    assert len(data) == 33
    assert all(d["execution_mode"] == "fixture" for d in data)
    assert all(d["description_snippet"] for d in data), "detail enrichment should populate descriptions"
    assert sum(1 for d in data if d["skills"]) >= 30

    merged = [d for d in data if d.get("duplicate_source_count", 1) > 1]
    assert len(merged) == 3
    for m in merged:
        assert len(m["sources"]) == 2
        assert len(m["source_urls"]) == 2
        assert len(m["source_job_ids"]) == 2

    manifest = json.loads((output_dir / "run_manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "success"
    assert manifest["execution_mode"] == "fixture"
    assert manifest["mode"] == "detail"
    assert manifest["final_records"] == 33
    assert manifest["cross_source_duplicates"] == 3
    assert set(manifest["per_source"]) == {"linkedin", "mycareersfuture", "jobstreet", "seek", "naukri", "weworkremotely"}
    qs = manifest["quality_summary"]
    assert qs["descriptions_pct"] == 100.0
    assert qs["required_completeness_pct"] == 100.0
    assert qs["skills_coverage_pct"] >= 90.0
    assert qs["valid_dates_pct"] >= 90.0
    assert qs["valid_urls_pct"] == 100.0
