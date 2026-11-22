"""Run controller (PRD sections 21-22).

Orchestrates exactly the existing Stage B pipeline: normalize -> filter ->
dedupe -> validate -> export. No source-specific logic lives here.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from app.core.config import ProjectConfig
from app.core.logging import set_log_context
from app.models.run import RunRecord
from app.pipeline.dedupe import DuplicateDetector
from app.pipeline.export import export_all, export_manifest
from app.pipeline.filter import FilterEngine
from app.pipeline.normalize import normalize_job
from app.pipeline.validate import calculate_quality_metrics, validate_all
from app.sources.base import JobSource

logger = logging.getLogger(__name__)


async def run_collection(
    config: ProjectConfig,
    source: JobSource,
    *,
    query: dict[str, Any],
    output_dir: str | None = None,
    execution_mode: str = "live",
) -> RunRecord:
    """Collect from `source`, then run the canonical pipeline and export."""
    mode = "detail" if hasattr(source, "_settings") and getattr(source._settings, "description", {}).get("mode") == "detail" else "card"
    proxy_enabled = bool(hasattr(source, "_settings") and getattr(source._settings, "proxy", {}).get("enabled"))
    
    run = RunRecord(
        source=source.source_id,
        location=str(query.get("location") or ""),
        execution_mode=execution_mode,
        mode=mode,
        proxy_enabled=proxy_enabled,
        proxy_type="webshare" if proxy_enabled else "none",
    )
    set_log_context(run_id=run.run_id, source=source.source_id)
    logger.info("run_started", {"run_id": run.run_id, "query": query, "source": source.source_id, "mode": execution_mode})

    try:
        raw = await source.search(query)
        run.discovered = len(raw)
        run.records_extracted = len(raw)

        normalized: list = []
        for record in raw:
            try:
                job = source.normalize(record)
                job.execution_mode = execution_mode
                normalized.append(job)
            except ValueError as exc:
                run.invalid += 1
                logger.warning("malformed_record", {"reason": str(exc), "source": source.source_id})
        run.normalized = len(normalized)

        filters = FilterEngine(config.filters)
        matched_jobs: list = []
        for job in normalized:
            decision = filters.apply(job)
            if decision.matched:
                job.category = decision.category
                matched_jobs.append(job)
            else:
                run.records_filtered += 1
                logger.info("filtered_out", {"job_id": job.job_id, "reason": decision.reason, "keyword": decision.keyword})
        run.matched = len(matched_jobs)

        detector = DuplicateDetector()
        deduped: list = []
        for job in matched_jobs:
            decision = detector.check(job)
            if decision.duplicate:
                run.duplicates += 1
                run.duplicates_removed += 1
                logger.info("duplicate", {"job_id": job.job_id, "reason": decision.reason})
            else:
                deduped.append(job)

        report = validate_all(deduped)
        run.invalid += len(deduped) - report.valid
        run.invalid_records = run.invalid
        run.final_records = report.valid
        valid_jobs = [job for job in deduped if job.data_quality_score == 1.0]

        run.quality_summary = calculate_quality_metrics(valid_jobs)

        out_path = Path(output_dir or str(config.settings.output_dir))
        out_path.mkdir(parents=True, exist_ok=True)
        paths = export_all(valid_jobs, out_path)
        run.output_files = [str(p) for p in paths.values()]

        status = "success" if len(valid_jobs) > 0 else ("partial" if len(raw) > 0 else "success")
        run.finish(status, final_records=len(valid_jobs))
        
        manifest_path = export_manifest(run.model_dump(mode="json"), out_path / "run_manifest.json")
        run.output_files.append(str(manifest_path))

        logger.info("run_finished", {"run_id": run.run_id, "final": run.final_records, "status": run.status})
    except Exception as exc:  # noqa: BLE001 - controller must degrade per-source, not crash
        err_msg = str(exc).lower()
        if any(w in err_msg for w in ("captcha", "authwall", "challenge", "blocking")):
            status = "blocked"
            reason = "LinkedIn guest authwall/CAPTCHA detected."
        else:
            status = "failed"
            reason = str(exc)

        run.finish(status, error=str(exc), failure_reason=reason, blocking_events=1 if status == "blocked" else 0)
        logger.error("run_degraded", {"run_id": run.run_id, "status": status, "reason": reason})

    return run