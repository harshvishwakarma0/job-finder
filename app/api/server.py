"""FastAPI Web Server for Job Intelligence Dashboard (Stage D1).

Exposes public REST API endpoints and serves the visual single-page dashboard.
Credentials and secrets are strictly excluded from all responses.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel, Field

from app.core.config import load_config
from app.models.job import Job
from app.pipeline.controller import run_collection
from app.pipeline.history import get_history_manager
from app.pipeline.validate import validate_all
from app.sources.linkedin import LinkedInJobsSource, LinkedInSettings
from app.sources.selectors import check_selector_health, load_selectors

app = FastAPI(
    title="Job Intelligence Pipeline API",
    description="Contest dashboard and data pipeline API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class RunRequest(BaseModel):
    source: str = "linkedin"
    location: str | None = "Singapore"
    category: str | None = "software_engineering"
    keywords: str | list[str] | None = None
    execution_mode: str = "fixture"  # fixture | live
    mode: str = "detail"  # detail | card
    limit: int = Field(default=20, ge=1, le=100)


class SelectorHealthRequest(BaseModel):
    source: str = "linkedin"


@app.get("/", response_class=HTMLResponse)
async def serve_dashboard() -> HTMLResponse:
    """Serve the static HTML dashboard single-page app."""
    static_path = Path(__file__).parent / "static" / "index.html"
    if not static_path.exists():
        raise HTTPException(status_code=404, detail="Dashboard index.html missing")
    return HTMLResponse(content=static_path.read_text(encoding="utf-8"))


@app.get("/api/config")
async def get_public_config() -> dict[str, Any]:
    """Return public configuration (categories, settings) without secrets."""
    config = load_config()
    return {
        "categories": {
            name: {
                "include": rules.include,
                "employment_types": rules.employment_types,
                "workplace_types": rules.workplace_types,
            }
            for name, rules in config.filters.categories.items()
        },
        "location": {
            "countries": config.filters.location.countries,
            "cities": config.filters.location.cities,
        },
        "defaults": {
            "output_dir": str(config.settings.output_dir),
            "timezone": config.settings.timezone,
        },
    }


@app.get("/api/sources")
async def get_sources() -> list[dict[str, Any]]:
    """Return status of all configured sources without exposing credentials."""
    import yaml
    config = load_config()
    caps_path = Path("config") / "capabilities.yaml"
    caps = {}
    if caps_path.exists():
        with open(caps_path, encoding="utf-8") as fh:
            caps = (yaml.safe_load(fh) or {}).get("capabilities", {})

    result = []
    for source_id, entry in config.sources.sources.items():
        name_map = {
            "linkedin": "LinkedIn Jobs",
            "mycareersfuture": "MyCareersFuture SG",
            "jobstreet": "JobStreet SG",
            "seek": "SEEK Australia",
            "naukri": "Naukri India",
            "weworkremotely": "We Work Remotely",
        }
        name = name_map.get(source_id, source_id.capitalize())
        region = entry.config.get("location", {}).get("country") if entry.config else None
        cap = caps.get(source_id, {})
        result.append({
            "source_id": source_id,
            "name": name,
            "enabled": entry.enabled,
            "implemented": bool(cap.get("implemented")),
            "fixture_tested": bool(cap.get("fixture_tested")),
            "live_tested": bool(cap.get("live_tested")),
            "live_status": cap.get("live_status", "unknown"),
            "max_jobs_per_query": entry.max_jobs_per_query if hasattr(entry, "max_jobs_per_query") else 100,
            "max_pages": entry.max_pages if hasattr(entry, "max_pages") else 10,
            "region": region,
            "remote": source_id == "weworkremotely",
        })
    return result


@app.get("/api/coverage")
async def get_coverage() -> dict[str, Any]:
    """Return source-group geographic coverage plus per-source verification state."""
    import yaml
    caps_path = Path("config") / "capabilities.yaml"
    if not caps_path.exists():
        raise HTTPException(status_code=404, detail="capabilities.yaml not found")
    with open(caps_path, encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    groups = data.get("source_groups", {})
    caps = data.get("capabilities", {})
    result = {}
    for region, group in groups.items():
        sources = []
        for sid in group.get("sources", []):
            cap = caps.get(sid, {})
            sources.append({
                "source_id": sid,
                "implemented": bool(cap.get("implemented")),
                "fixture_tested": bool(cap.get("fixture_tested")),
                "live_tested": bool(cap.get("live_tested")),
                "live_status": cap.get("live_status", "unknown"),
            })
        result[region] = {
            "sources": sources,
            "status": group.get("status", "UNKNOWN"),
        }
    return {"source_groups": result}


@app.get("/api/capabilities")
async def get_capabilities() -> dict[str, Any]:
    """Return the source capability matrix from config/capabilities.yaml."""
    import yaml
    caps_path = Path("config") / "capabilities.yaml"
    if not caps_path.exists():
        raise HTTPException(status_code=404, detail="capabilities.yaml not found")
    with open(caps_path, encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    return data.get("capabilities", {})


@app.get("/api/runs")
async def get_runs(limit: int = 50) -> list[dict[str, Any]]:
    """Return recent run provenance logs."""
    history = get_history_manager()
    return history.get_runs(limit=limit)


@app.get("/api/runs/{run_id}")
async def get_run_by_id(run_id: str) -> dict[str, Any]:
    """Return details of a specific canonical RunRecord."""
    history = get_history_manager()
    run_data = history.get_run(run_id)
    if not run_data:
        raise HTTPException(status_code=404, detail=f"Run record not found: {run_id}")
    return run_data


@app.get("/api/jobs")
async def get_jobs(
    run_id: str | None = None,
    source: str | None = None,
    category: str | None = None,
    workplace_type: str | None = None,
    employment_type: str | None = None,
    keyword: str | None = None,
    min_quality_score: float = Query(default=0.0, ge=0.0, le=1.0),
) -> list[dict[str, Any]]:
    """Return normalized jobs for a run or latest run, supporting UI filters."""
    history = get_history_manager()
    target_run = history.get_run(run_id) if run_id else history.get_latest_run()
    if not target_run:
        return []

    # Find jobs.json artifact location
    output_files = target_run.get("output_files") or []
    json_path = None
    for path_str in output_files:
        if path_str.endswith("jobs.json") and Path(path_str).exists():
            json_path = Path(path_str)
            break

    if not json_path:
        # Fallback to output/showcase/jobs.json or output/demo/jobs.json
        possible = [
            Path("output/showcase/jobs.json"),
            Path("output/demo/jobs.json"),
            Path("output/jobs.json"),
        ]
        for p in possible:
            if p.exists():
                json_path = p
                break

    if not json_path or not json_path.exists():
        return []

    try:
        raw_data = json.loads(json_path.read_text(encoding="utf-8"))
    except Exception:
        return []

    filtered: list[dict[str, Any]] = []
    kw_low = keyword.lower().strip() if keyword else None

    for job in raw_data:
        if source and job.get("source") != source:
            continue
        if category and job.get("category") != category:
            continue
        if workplace_type and job.get("workplace_type") != workplace_type:
            continue
        if employment_type and job.get("employment_type") != employment_type:
            continue
        score = job.get("data_quality_score")
        if score is not None and score < min_quality_score:
            continue
        if kw_low:
            haystack = f"{job.get('job_title', '')} {job.get('company', '')} {job.get('location', '')} {' '.join(job.get('skills') or [])}".lower()
            if kw_low not in haystack:
                continue
        filtered.append(job)

    return filtered


@app.post("/api/run")
async def execute_run(req: RunRequest) -> dict[str, Any]:
    """Trigger a collection run (live or fixture mode)."""
    config = load_config()
    source_id = req.source
    if source_id not in config.sources.sources:
        raise HTTPException(status_code=400, detail=f"Unknown source: {source_id}")

    entry = config.sources.sources[source_id]
    if not entry.enabled:
        raise HTTPException(status_code=400, detail=f"Source disabled: {source_id}")

    # Build query
    keywords = req.keywords
    if req.execution_mode == "fixture" and not keywords:
        query_keywords = None
    else:
        if not keywords and req.category:
            cat_rules = config.filters.categories.get(req.category)
            if cat_rules:
                keywords = cat_rules.include
        if isinstance(keywords, str):
            keywords = [keywords]
        query_keywords = keywords

    query = {
        "keywords": query_keywords,
        "location": req.location,
        "limit": req.limit,
    }

    # Setup adapter
    settings_dict = entry.config.copy()
    settings_dict["description"] = {"mode": req.mode}

    from app.core.config import RateLimitConfig

    if source_id == "seek":
        from app.sources.seek import SeekJobsSource, SeekSettings
        if req.execution_mode == "fixture":
            fast_rate = RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0, concurrency=1, max_retries=0)
            fixture_path = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "seek" / "jobs_page.html"
            html = fixture_path.read_text(encoding="utf-8") if fixture_path.exists() else ""
            from run import SmartFakeFetcher
            fetcher = SmartFakeFetcher(html, source_id="seek")
            rate_limit = fast_rate
        else:
            rate_limit = config.settings.rate_limit

        source_adapter = SeekJobsSource(
            SeekSettings.model_validate(settings_dict),
            load_selectors("seek"),
            rate_limit=rate_limit,
            max_jobs_per_query=req.limit,
            max_pages=1,
            fetcher=fetcher,
        )
    elif source_id == "jobstreet":
        from app.sources.jobstreet import JobStreetJobsSource, JobStreetSettings
        if req.execution_mode == "fixture":
            fast_rate = RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0, concurrency=1, max_retries=0)
            fixture_path = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "jobstreet" / "jobs_page.html"
            html = fixture_path.read_text(encoding="utf-8") if fixture_path.exists() else ""
            from run import SmartFakeFetcher
            fetcher = SmartFakeFetcher(html, source_id="jobstreet")
            rate_limit = fast_rate
        else:
            rate_limit = config.settings.rate_limit

        source_adapter = JobStreetJobsSource(
            JobStreetSettings.model_validate(settings_dict),
            load_selectors("jobstreet"),
            rate_limit=rate_limit,
            max_jobs_per_query=req.limit,
            max_pages=1,
            fetcher=fetcher,
        )
    elif source_id == "mycareersfuture":
        from app.sources.mycareersfuture import MyCareersFutureJobsSource, MyCareersFutureSettings
        if req.execution_mode == "fixture":
            fast_rate = RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0, concurrency=1, max_retries=0)
            fixture_path = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "mycareersfuture" / "jobs_page.html"
            html = fixture_path.read_text(encoding="utf-8") if fixture_path.exists() else ""
            from run import SmartFakeFetcher
            fetcher = SmartFakeFetcher(html, source_id="mycareersfuture")
            rate_limit = fast_rate
        else:
            rate_limit = config.settings.rate_limit

        source_adapter = MyCareersFutureJobsSource(
            MyCareersFutureSettings.model_validate(settings_dict),
            load_selectors("mycareersfuture"),
            rate_limit=rate_limit,
            max_jobs_per_query=req.limit,
            max_pages=1,
            fetcher=fetcher,
        )
    elif source_id == "naukri":
        from app.sources.naukri import NaukriJobsSource, NaukriSettings
        if req.execution_mode == "fixture":
            fast_rate = RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0, concurrency=1, max_retries=0)
            fixture_path = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "naukri" / "jobs_page.html"
            html = fixture_path.read_text(encoding="utf-8") if fixture_path.exists() else ""
            from run import SmartFakeFetcher
            fetcher = SmartFakeFetcher(html, source_id="naukri")
            rate_limit = fast_rate
        else:
            rate_limit = config.settings.rate_limit
            fetcher = None

        source_adapter = NaukriJobsSource(
            NaukriSettings.model_validate(settings_dict),
            load_selectors("naukri"),
            rate_limit=rate_limit,
            max_jobs_per_query=req.limit,
            max_pages=1,
            fetcher=fetcher,
        )
    elif source_id == "weworkremotely":
        from app.sources.weworkremotely import WWRJobsSource, WWRSettings
        if req.execution_mode == "fixture":
            fast_rate = RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0, concurrency=1, max_retries=0)
            fixture_path = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "weworkremotely" / "jobs_page.html"
            html = fixture_path.read_text(encoding="utf-8") if fixture_path.exists() else ""
            from run import SmartFakeFetcher
            fetcher = SmartFakeFetcher(html, source_id="weworkremotely")
            rate_limit = fast_rate
        else:
            rate_limit = config.settings.rate_limit
            fetcher = None

        source_adapter = WWRJobsSource(
            WWRSettings.model_validate(settings_dict),
            load_selectors("weworkremotely"),
            rate_limit=rate_limit,
            max_jobs_per_query=req.limit,
            max_pages=1,
            fetcher=fetcher,
        )
    else:
        if req.execution_mode == "fixture":
            fast_rate = RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0, concurrency=1, max_retries=0)
            fixture_path = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "linkedin" / "jobs_page.html"
            html = fixture_path.read_text(encoding="utf-8") if fixture_path.exists() else ""
            from run import SmartFakeFetcher
            fetcher = SmartFakeFetcher(html, source_id="linkedin")
            rate_limit = fast_rate
        else:
            rate_limit = config.settings.rate_limit
            fetcher = None

        source_adapter = LinkedInJobsSource(
            LinkedInSettings.model_validate(settings_dict),
            load_selectors("linkedin"),
            rate_limit=rate_limit,
            max_jobs_per_query=req.limit,
            max_pages=1,
            fetcher=fetcher,
        )

    out_dir = Path("output") / f"run_{req.execution_mode}_{req.mode}"
    run_record = await run_collection(
        config, source_adapter, query=query, output_dir=out_dir, execution_mode=req.execution_mode
    )

    history = get_history_manager()
    history.add_run(run_record)
    return run_record.model_dump(mode="json")


@app.post("/api/showcase")
async def execute_showcase() -> dict[str, Any]:
    """Trigger contest showcase execution (fixture detail mode)."""
    return await execute_run(RunRequest(
        source="linkedin",
        location="Singapore",
        category="software_engineering",
        execution_mode="fixture",
        mode="detail",
        limit=20,
    ))


@app.post("/api/validate-selectors")
async def validate_selectors_endpoint(req: SelectorHealthRequest) -> dict[str, Any]:
    """Validate selector health offline against the source HTML fixture."""
    source_id = req.source
    fixture_path = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / source_id / "jobs_page.html"
    if not fixture_path.exists():
        raise HTTPException(status_code=404, detail=f"No fixture found for source {source_id}")

    selectors = load_selectors(source_id)
    html = fixture_path.read_text(encoding="utf-8")
    report = check_selector_health(html, selectors)
    return {
        "healthy": report.healthy,
        "fields": [
            {
                "field": f.field,
                "ok": f.ok,
                "matched": f.matched,
                "selector": f.selector,
                "tested": f.tested,
            }
            for f in report.fields
        ],
    }


@app.get("/api/outputs/{run_id}/{filename}")
async def download_output_file(run_id: str, filename: str) -> FileResponse:
    """Download exported files (jobs.csv, jobs.json, jobs.jsonl, run_manifest.json)."""
    if filename not in {"jobs.csv", "jobs.json", "jobs.jsonl", "run_manifest.json"}:
        raise HTTPException(status_code=400, detail=f"Invalid filename requested: {filename}")

    history = get_history_manager()
    run_data = history.get_run(run_id)
    if not run_data:
        # Check standard output subdirectories
        for sub in ("showcase", "demo", f"run_fixture_detail", f"run_live_detail"):
            path = Path("output") / sub / filename
            if path.exists():
                return FileResponse(path, filename=filename)
        raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")

    for file_path_str in run_data.get("output_files") or []:
        p = Path(file_path_str)
        if p.name == filename and p.exists():
            return FileResponse(p, filename=filename)

    raise HTTPException(status_code=404, detail=f"File {filename} not found for run {run_id}")
