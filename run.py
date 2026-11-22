"""CLI entry point (PRD sections 21, 18, 22).

python run.py --source linkedin --location Singapore --category software_engineering --limit 10
python run.py --source linkedin --all-categories --dry-run
python run.py validate-selectors --source linkedin
python run.py validate-output output/jobs.json
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from app.core.config import load_config
from app.core.logging import setup_logging
from app.pipeline.controller import run_collection
from app.pipeline.validate import validate_all, calculate_quality_metrics
from app.sources.linkedin import LinkedInJobsSource, LinkedInSettings
from app.sources.selectors import load_selectors, check_selector_health
from app.models.job import Job


def _adapter_factory(config, source_id: str):
    """Wire a configured source adapter (registry grows with new sources)."""
    sources = config.sources.sources
    if source_id not in sources:
        raise SystemExit(f"unknown source: {source_id!r} (configured: {', '.join(sources)})")
    entry = sources[source_id]
    if not entry.enabled:
        raise SystemExit(f"source disabled in config/sources.yaml: {source_id!r}")
    if source_id == "linkedin":
        return LinkedInJobsSource(
            LinkedInSettings.model_validate(entry.config),
            load_selectors("linkedin"),
            rate_limit=config.settings.rate_limit,
            max_jobs_per_query=entry.max_jobs_per_query,
            max_pages=entry.max_pages,
        )
    if source_id == "mycareersfuture":
        from app.sources.mycareersfuture import MyCareersFutureJobsSource, MyCareersFutureSettings
        return MyCareersFutureJobsSource(
            MyCareersFutureSettings.model_validate(entry.config),
            load_selectors("mycareersfuture"),
            rate_limit=config.settings.rate_limit,
            max_jobs_per_query=entry.max_jobs_per_query,
            max_pages=entry.max_pages,
        )
    if source_id == "jobstreet":
        from app.sources.jobstreet import JobStreetJobsSource, JobStreetSettings
        return JobStreetJobsSource(
            JobStreetSettings.model_validate(entry.config),
            load_selectors("jobstreet"),
            rate_limit=config.settings.rate_limit,
            max_jobs_per_query=entry.max_jobs_per_query,
            max_pages=entry.max_pages,
        )
    if source_id == "seek":
        from app.sources.seek import SeekJobsSource, SeekSettings
        return SeekJobsSource(
            SeekSettings.model_validate(entry.config),
            load_selectors("seek"),
            rate_limit=config.settings.rate_limit,
            max_jobs_per_query=entry.max_jobs_per_query,
            max_pages=entry.max_pages,
        )
    if source_id == "naukri":
        from app.sources.naukri import NaukriJobsSource, NaukriSettings
        return NaukriJobsSource(
            NaukriSettings.model_validate(entry.config),
            load_selectors("naukri"),
            rate_limit=config.settings.rate_limit,
            max_jobs_per_query=entry.max_jobs_per_query,
            max_pages=entry.max_pages,
        )
    if source_id == "weworkremotely":
        from app.sources.weworkremotely import WWRJobsSource, WWRSettings
        return WWRJobsSource(
            WWRSettings.model_validate(entry.config),
            load_selectors("weworkremotely"),
            rate_limit=config.settings.rate_limit,
            max_jobs_per_query=entry.max_jobs_per_query,
            max_pages=entry.max_pages,
        )
    raise SystemExit(f"no adapter implemented for source: {source_id!r}")


def _keywords_for_categories(config, categories: list[str] | None, all_categories: bool) -> list[str] | None:
    if all_categories:
        return [kw for rules in config.filters.categories.values() for kw in rules.include]
    if categories:
        keywords: list[str] = []
        for name in categories:
            rules = config.filters.categories.get(name)
            if rules is None:
                raise SystemExit(f"unknown category: {name!r} (configured: {', '.join(config.filters.categories)})")
            keywords.extend(rules.include)
        return keywords
    return None


def cmd_validate_selectors(args) -> int:
    config = load_config(args.config)
    source = args.source[0]
    selectors = load_selectors(source, args.config)
    fixture = Path(__file__).parent / "tests" / "fixtures" / source / "jobs_page.html"
    if not fixture.exists():
        print(f"no fixture at {fixture}; run with --live to test against LinkedIn", file=sys.stderr)
        return 1
    report = check_selector_health(fixture.read_text(encoding="utf-8"), selectors)
    print(report.render(source.capitalize()))
    return 0 if report.healthy == len(report.fields) else 1


def cmd_validate_output(args) -> int:
    path = Path(args.file)
    data = json.loads(path.read_text(encoding="utf-8"))
    jobs = [Job.model_validate(record) for record in data]
    report = validate_all(jobs)
    print(f"checked={report.checked} valid={report.valid} dates_valid={report.dates_valid} duplicate_urls={report.duplicate_urls}")
    for issue in report.issues[:20]:
        print(f"  {issue.job_id} {issue.field} {issue.code}: {issue.message}")
    return 0 if report.valid == report.checked else 1


async def cmd_run(args) -> int:
    config = load_config(args.config)
    setup_logging(args.log_level)
    source_id = args.source[0]
    source = _adapter_factory(config, source_id)

    if args.dry_run:
        print("DRY RUN - no network requests")
        print(f"Source:        {source.source_id}")
        print(f"Enabled:       {config.sources.sources[source_id].enabled}")
        print(f"Max jobs:      {args.limit or config.sources.sources[source_id].max_jobs_per_query}")
        print(f"Max pages:     {config.sources.sources[source_id].max_pages}")
        print(f"Keywords:      {args.keywords or _keywords_for_categories(config, args.category, args.all_categories) or source._settings.keywords}")
        print(f"Location:      {args.location or source._settings.location_label}")
        print("Pipeline:      normalize -> filter -> dedupe -> validate -> export")
        return 0

    keywords = _keywords_for_categories(config, args.category, args.all_categories)
    query = {
        "keywords": keywords,
        "location": args.location,
        "limit": args.limit,
    }
    run = await run_collection(config, source, query=query)
    print(run.render())
    return 0 if run.status == "success" else 1


class SmartFakeFetcher:
    def __init__(self, search_html: str, source_id: str = "linkedin"):
        self._search_html = search_html
        self.source_id = source_id

    async def fetch(self, url: str) -> str:
        root = Path(__file__).resolve().parent
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        if "naukri" in url or self.source_id == "naukri":
            if "/job-listings/" in url or "NKR-" in url:
                from tests.fixtures.naukri.detail_pages import get_naukri_detail_html_for_url
                return get_naukri_detail_html_for_url(url)
            return self._search_html
        if "seek" in url or self.source_id == "seek":
            if "/job/" in url or "/view/" in url:
                from tests.fixtures.seek.detail_pages import get_seek_detail_html_for_url
                return get_seek_detail_html_for_url(url)
            return self._search_html
        if "jobstreet" in url or "js" in url or self.source_id == "jobstreet":
            if "/job/" in url or "/view/" in url:
                from tests.fixtures.jobstreet.detail_pages import get_jobstreet_detail_html_for_url
                return get_jobstreet_detail_html_for_url(url)
            return self._search_html
        if "mycareersfuture" in url or "mcf" in url or self.source_id == "mycareersfuture":
            if "/job/" in url or "/view/" in url:
                from tests.fixtures.mycareersfuture.detail_pages import get_mcf_detail_html_for_url
                return get_mcf_detail_html_for_url(url)
            return self._search_html
        if "weworkremotely" in url or self.source_id == "weworkremotely":
            if "/remote-jobs/" in url:
                from tests.fixtures.weworkremotely.detail_pages import get_wwr_detail_html_for_url
                return get_wwr_detail_html_for_url(url)
            return self._search_html
        if "/jobs/view/" in url or "/view/" in url:
            from tests.fixtures.linkedin.detail_pages import get_detail_html_for_url
            return get_detail_html_for_url(url)
        return self._search_html

    async def close(self) -> None:
        pass


def validate_export_files(output_dir: str | Path, expected_records: int = 6) -> bool:
    out = Path(output_dir)
    csv_file = out / "jobs.csv"
    json_file = out / "jobs.json"
    jsonl_file = out / "jobs.jsonl"
    manifest_file = out / "run_manifest.json"

    assert csv_file.exists() and csv_file.stat().st_size > 0, "jobs.csv missing or empty"
    assert json_file.exists() and json_file.stat().st_size > 0, "jobs.json missing or empty"
    assert jsonl_file.exists() and jsonl_file.stat().st_size > 0, "jobs.jsonl missing or empty"
    assert manifest_file.exists() and manifest_file.stat().st_size > 0, "run_manifest.json missing or empty"

    import csv
    with open(csv_file, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        assert len(rows) == expected_records, f"CSV expected {expected_records} rows, got {len(rows)}"
        assert reader.fieldnames and "job_title" in reader.fieldnames and "company" in reader.fieldnames and "execution_mode" in reader.fieldnames

    data = json.loads(json_file.read_text(encoding="utf-8"))
    assert len(data) == expected_records, f"JSON expected {expected_records} records, got {len(data)}"
    assert all(r.get("execution_mode") == "fixture" for r in data)

    lines = [json.loads(line) for line in jsonl_file.read_text(encoding="utf-8").strip().split("\n") if line.strip()]
    assert len(lines) == expected_records, f"JSONL expected {expected_records} lines, got {len(lines)}"
    assert all("text" in record and record["execution_mode"] == "fixture" for record in lines)

    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    assert manifest["status"].lower() == "success"
    assert manifest["final_records"] == expected_records
    return True


def print_sample_jobs_preview(jobs_json_path: Path) -> None:
    data = json.loads(jobs_json_path.read_text(encoding="utf-8"))
    print("SAMPLE JOBS")
    print("-" * 40)
    for idx, job in enumerate(data[:3], start=1):
        desc = (job.get("description_snippet") or "").strip()
        truncated_desc = (desc[:100] + "...") if len(desc) > 100 else desc
        skills_str = ", ".join(job.get("skills") or []) or "Not specified"
        workplace = (job.get("workplace_type") or "Not Specified").capitalize()
        employment = (job.get("employment_type") or "Not Specified").capitalize()
        post_date = job.get("post_date") or job.get("raw_post_date") or "-"

        print(f"\n{idx}. {job.get('job_title')} ({job.get('source', 'linkedin').capitalize()})")
        print(f"   Company:    {job.get('company')}")
        print(f"   Location:   {job.get('location')}")
        print(f"   Workplace:  {workplace}")
        print(f"   Employment: {employment}")
        print(f"   Posted:     {post_date}")
        print(f"   Skills:     {skills_str}")
        print(f"   Description: {truncated_desc}")
    print("")


async def cmd_demo(args, mode: str = "card", showcase: bool = False) -> int:
    config = load_config(getattr(args, "config", "config"))
    setup_logging(getattr(args, "log_level", "INFO"))
    requested_sources = getattr(args, "source", None) or ["linkedin"]
    if isinstance(requested_sources, str):
        requested_sources = [requested_sources]
    if "all" in requested_sources:
        requested_sources = ["linkedin", "mycareersfuture", "jobstreet", "seek", "naukri", "weworkremotely"]

    from app.core.config import RateLimitConfig
    fast_rate = RateLimitConfig(min_delay_seconds=0.0, max_delay_seconds=0.0, concurrency=1, max_retries=0)

    runs = []
    for sid in requested_sources:
        if sid not in config.sources.sources:
            continue
        entry = config.sources.sources[sid]
        if not entry.enabled and sid not in ("mycareersfuture", "jobstreet", "seek", "naukri"):
            continue

        fixture_path = Path(__file__).parent / "tests" / "fixtures" / sid / "jobs_page.html"
        if not fixture_path.exists():
            continue

        html = fixture_path.read_text(encoding="utf-8")
        settings_dict = entry.config.copy() if entry.config else {}
        settings_dict["description"] = {"mode": mode}

        if sid == "naukri":
            from app.sources.naukri import NaukriJobsSource, NaukriSettings
            source = NaukriJobsSource(
                NaukriSettings.model_validate(settings_dict),
                load_selectors("naukri"),
                rate_limit=fast_rate,
                max_jobs_per_query=20,
                max_pages=1,
                fetcher=SmartFakeFetcher(html, source_id="naukri"),
            )
        elif sid == "seek":
            from app.sources.seek import SeekJobsSource, SeekSettings
            source = SeekJobsSource(
                SeekSettings.model_validate(settings_dict),
                load_selectors("seek"),
                rate_limit=fast_rate,
                max_jobs_per_query=20,
                max_pages=1,
                fetcher=SmartFakeFetcher(html, source_id="seek"),
            )
        elif sid == "jobstreet":
            from app.sources.jobstreet import JobStreetJobsSource, JobStreetSettings
            source = JobStreetJobsSource(
                JobStreetSettings.model_validate(settings_dict),
                load_selectors("jobstreet"),
                rate_limit=fast_rate,
                max_jobs_per_query=20,
                max_pages=1,
                fetcher=SmartFakeFetcher(html, source_id="jobstreet"),
            )
        elif sid == "mycareersfuture":
            from app.sources.mycareersfuture import MyCareersFutureJobsSource, MyCareersFutureSettings
            source = MyCareersFutureJobsSource(
                MyCareersFutureSettings.model_validate(settings_dict),
                load_selectors("mycareersfuture"),
                rate_limit=fast_rate,
                max_jobs_per_query=20,
                max_pages=1,
                fetcher=SmartFakeFetcher(html, source_id="mycareersfuture"),
            )
        elif sid == "weworkremotely":
            from app.sources.weworkremotely import WWRJobsSource, WWRSettings
            source = WWRJobsSource(
                WWRSettings.model_validate(settings_dict),
                load_selectors("weworkremotely"),
                rate_limit=fast_rate,
                max_jobs_per_query=20,
                max_pages=1,
                fetcher=SmartFakeFetcher(html, source_id="weworkremotely"),
            )
        else:
            source = LinkedInJobsSource(
                LinkedInSettings.model_validate(settings_dict),
                load_selectors("linkedin"),
                rate_limit=fast_rate,
                max_jobs_per_query=20,
                max_pages=1,
                fetcher=SmartFakeFetcher(html, source_id="linkedin"),
            )

        loc = settings_dict.get("location", {}).get("country") or "Singapore"
        query = {"keywords": None, "location": loc, "limit": 20}
        run_out = Path(args.output) if len(requested_sources) == 1 else Path(args.output) / sid
        run = await run_collection(config, source, query=query, output_dir=run_out, execution_mode="fixture")
        runs.append(run)
        print(run.render())

    if len(runs) == 1:
        run = runs[0]
        if run.quality_summary:
            qs = run.quality_summary
            print("DATA QUALITY SCORECARD")
            print("-" * 40)
            print(f"Records                    {qs.get('total_records', 0)}")
            print(f"Required fields complete   {qs.get('required_completeness_pct', 0)}%")
            print(f"Valid URLs                 {qs.get('valid_urls_pct', 0)}%")
            print(f"Valid dates                {qs.get('valid_dates_pct', 0)}%")
            print(f"Descriptions non-empty     {qs.get('descriptions_pct', 0)}%")
            print(f"Skills coverage            {qs.get('skills_coverage_pct', 0)}%")
            print(f"Unique URLs                {qs.get('unique_urls_pct', 0)}%")
            print(f"Duplicate rate             {qs.get('duplicate_rate_pct', 0)}%")
            print(f"IT relevance               {qs.get('it_relevance_pct', 100)}%")
            print(f"Average quality score      {qs.get('avg_quality_score', 1.0)} / 1.0")
            print("")
        if run.status.lower() in ("success", "partial"):
            validate_export_files(args.output, expected_records=run.final_records)
            print_sample_jobs_preview(Path(args.output) / "jobs.json")
    elif len(runs) > 1:
        from app.pipeline.dedupe import DuplicateDetector
        detector = DuplicateDetector()
        all_jobs = []
        for r in runs:
            json_file = Path(args.output) / r.source / "jobs.json"
            if json_file.exists():
                data = json.loads(json_file.read_text(encoding="utf-8"))
                for jdict in data:
                    all_jobs.append(Job.model_validate(jdict))

        unique_jobs = []
        dupes_count = 0
        for j in all_jobs:
            dec = detector.check(j)
            if dec.duplicate:
                dupes_count += 1
            else:
                unique_jobs.append(j)

        print("MULTI-SOURCE DEMO SUMMARY")
        print("=" * 40)
        total_discovered = sum(r.discovered for r in runs)
        for r in runs:
            label = "WeWorkRemotely" if r.source == "weworkremotely" else r.source.capitalize()
            print(f"{label:<20} {r.final_records} jobs")
        print("-" * 40)
        print(f"Total Discovered     {total_discovered}")
        print(f"Cross-Source Dupes   {dupes_count}")
        print(f"Final Unique Jobs    {len(unique_jobs)}\n")

        print("GEOGRAPHIC COVERAGE")
        print("-" * 40)
        coverage = {
            "Singapore": any(r.source in ("linkedin", "mycareersfuture", "jobstreet") and r.final_records for r in runs),
            "Australia": any(r.source == "seek" and r.final_records for r in runs),
            "India": any(r.source == "naukri" and r.final_records for r in runs),
            "United States Remote": any(r.source == "weworkremotely" and r.final_records for r in runs),
        }
        for region, covered in coverage.items():
            print(f"{'OK' if covered else '--':<4} {region}")
        print("")

        if showcase:
            from app.pipeline.export import export_all
            from app.pipeline.controller import RunRecord

            out_dir = Path(args.output)
            out_dir.mkdir(parents=True, exist_ok=True)
            export_all(unique_jobs, out_dir)

            qs = calculate_quality_metrics(unique_jobs)

            manifest = RunRecord(
                source="all",
                execution_mode="fixture",
                mode="detail",
                discovered=len(all_jobs),
                final_records=len(unique_jobs),
                status="success",
                quality_summary=qs,
            )
            manifest_data = manifest.model_dump(mode="json", exclude_none=True)
            manifest_data["per_source"] = {r.source: r.final_records for r in runs}
            manifest_data["cross_source_duplicates"] = dupes_count
            (out_dir / "run_manifest.json").write_text(
                json.dumps(manifest_data, indent=2), encoding="utf-8"
            )

            print("CONTEST SHOWCASE DATASET")
            print("-" * 40)
            print(f"Final records:           {qs.get('total_records', 0)}")
            print(f"Required fields:         {qs.get('required_completeness_pct', 0):.1f}%")
            print(f"Descriptions:            {qs.get('descriptions_pct', 0):.1f}%")
            print(f"Skills coverage:         {qs.get('skills_coverage_pct', 0):.1f}%")
            print(f"Valid URLs:              {qs.get('valid_urls_pct', 0):.1f}%")
            print(f"Valid dates:             {qs.get('valid_dates_pct', 0):.1f}%")
            print(f"Unique URLs:             {qs.get('unique_urls_pct', 0):.1f}%")
            print(f"IT relevance:            {qs.get('it_relevance_pct', 0):.1f}%")
            print(f"Average quality:         {qs.get('avg_quality_score', 1.0):.2f}")
            print("")
            print(f"Exports written to:      {out_dir}")

    return 0


async def cmd_showcase(args) -> int:
    print("JOB INTELLIGENCE SHOWCASE")
    print("=" * 40)
    print("Executing detail-mode pipeline against curated fixture dataset...")
    print("")
    return await cmd_demo(args, mode="detail", showcase=True)


def cmd_info(args) -> int:
    import yaml
    config_dir = Path(getattr(args, "config", "config"))
    config = load_config(str(config_dir))

    # Load capabilities matrix if present
    caps_path = config_dir / "capabilities.yaml"
    caps: dict = {}
    if caps_path.exists():
        with open(caps_path, encoding="utf-8") as fh:
            raw_caps = yaml.safe_load(fh) or {}
        caps = raw_caps.get("capabilities", {})

    _STATUS_ICONS = {
        "blocked":  "BLOCKED",
        "unknown":  "UNKNOWN",
        "ready":    "READY  ",
        "disabled": "------",
    }
    _FIXTURE_ICONS = {"true": "YES", "false": "---"}

    # ---- Source Capability Matrix -----------------------------------------
    header = f"  {'Source':<18} {'Region':<12} {'Impl':<6} {'Fixture':<8} {'Live':<10}"
    divider = "  " + "-" * (len(header) - 2)
    matrix_rows = [header, divider]

    _DISPLAY_ORDER = ["linkedin", "mycareersfuture", "jobstreet", "seek", "naukri", "weworkremotely", "remote_us"]
    for sid in _DISPLAY_ORDER:
        entry = config.sources.sources.get(sid)
        enabled = bool(entry and entry.enabled)
        cap = caps.get(sid, {})
        impl = "YES" if cap.get("implemented", enabled) else "---"
        fixture = "YES" if cap.get("fixture_tested") else ("---" if not enabled else "NO ")
        live_status_raw = cap.get("live_status", "unknown" if enabled else "disabled")
        live_status = _STATUS_ICONS.get(live_status_raw, live_status_raw.upper()[:7])
        region = cap.get("region", "Global")
        label = sid.capitalize() if sid not in ("mycareersfuture", "weworkremotely") else ("MyCareersFuture" if sid == "mycareersfuture" else "WeWorkRemotely")
        mark = "x" if enabled else " "
        matrix_rows.append(
            f"  [{mark}] {label:<16} {region:<12} {impl:<6} {fixture:<8} {live_status}"
        )

    sources_str = "\n".join(matrix_rows)
    print(f"""JOB INTELLIGENCE PIPELINE
========================================
Source Capability Matrix
{sources_str}

  live_status: READY=live-verified, UNKNOWN=fixture-only, BLOCKED=authwall/CAPTCHA

Source Groups (geographic coverage)
  Singapore          LinkedIn Jobs + MyCareersFuture SG + JobStreet SG
  Australia          SEEK Australia
  India              Naukri India
  US Remote          We Work Remotely

Pipeline Architecture
  [x] Normalize (Canonical schema mapping)
  [x] Filter (YAML keyword & location rules)
  [x] Deduplicate (URL + Source ID + Fingerprint)
  [x] Validate (Per-record quality scoring)
  [x] Export (CSV / JSON / JSONL / Manifest)

Export Formats
  [x] CSV (Tabular data export)
  [x] JSON (Structured document export)
  [x] JSONL (GenAI embedding & RAG input)
  [x] Run Manifest (Auditable run provenance)

Reliability & Security
  [x] Rate limiting (Paced delays & concurrency)
  [x] Bounded retries (Exponential backoff & jitter)
  [x] Proxy abstraction (Webshare / Apify)
  [x] Selector health (Offline HTML testing)

GenAI & Auditing
  [x] Line-by-line JSONL ingestion format
  [x] Derived text line generation
  [x] Provenance metadata (execution_mode: live|fixture)
""")
    return 0

def cmd_dashboard(args) -> int:
    import uvicorn
    from app.api.server import app
    print("JOB INTELLIGENCE DASHBOARD")
    print("=" * 40)
    print(f"Server starting on http://{args.host}:{args.port}")
    print("Press Ctrl+C to stop.\n")
    uvicorn.run(app, host=args.host, port=args.port, log_level=args.log_level.lower())
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="run.py", description="Job intelligence pipeline (PRD)")
    sub = parser.add_subparsers(dest="command")

    run_p = sub.add_parser("run", help="collect and export jobs")
    run_p.add_argument("--source", required=True, nargs="+")
    run_p.add_argument("--location")
    run_p.add_argument("--category", nargs="+")
    run_p.add_argument("--all-categories", action="store_true")
    run_p.add_argument("--keywords", nargs="+")
    run_p.add_argument("--limit", type=int, help="max jobs (default: source config)")
    run_p.add_argument("--dry-run", action="store_true")
    run_p.add_argument("--config", default="config")
    run_p.add_argument("--log-level", default="INFO")
    run_p.set_defaults(func=cmd_run)

    demo_p = sub.add_parser("demo", help="run pipeline against curated offline fixture dataset")
    demo_p.add_argument("--source", nargs="+", default=["linkedin"])
    demo_p.add_argument("--config", default="config")
    demo_p.add_argument("--output", default="output/demo")
    demo_p.add_argument("--log-level", default="INFO")
    demo_p.set_defaults(func=cmd_demo)

    show_p = sub.add_parser("showcase", help="run interactive contest showcase demonstration")
    show_p.add_argument("--source", nargs="+", default=["linkedin"])
    show_p.add_argument("--config", default="config")
    show_p.add_argument("--output", default="output/showcase")
    show_p.add_argument("--log-level", default="INFO")
    show_p.set_defaults(func=cmd_showcase)

    dash_p = sub.add_parser("dashboard", help="start local web dashboard server")
    dash_p.add_argument("--host", default="127.0.0.1")
    dash_p.add_argument("--port", type=int, default=8000)
    dash_p.add_argument("--config", default="config")
    dash_p.add_argument("--log-level", default="INFO")
    dash_p.set_defaults(func=cmd_dashboard)

    info_p = sub.add_parser("info", help="show pipeline architecture & feature status")
    info_p.set_defaults(func=cmd_info)

    sel_p = sub.add_parser("validate-selectors", help="check selector health offline against the fixture")
    sel_p.add_argument("--source", required=True, nargs="+")
    sel_p.add_argument("--config", default="config")
    sel_p.set_defaults(func=cmd_validate_selectors)

    out_p = sub.add_parser("validate-output", help="validate an exported JSON file")
    out_p.add_argument("file")
    out_p.set_defaults(func=cmd_validate_output)

    args = parser.parse_args(argv)
    if not hasattr(args, "func"):
        parser.print_help()
        return 2
    if args.command in ("run", "demo", "showcase"):
        return asyncio.run(args.func(args))
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())