# Job Intelligence

## What it is

A configurable multi-source job intelligence pipeline: six source adapters
(LinkedIn, MyCareersFuture, JobStreet, SEEK, Naukri, We Work Remotely) feed a
single canonical job model, which is normalized, filtered, cross-source
deduplicated, validated and exported to CSV / JSON / JSONL with full
provenance. The GenAI-ready JSONL output carries a derived `text` line for
embedding and RAG retrieval. A FastAPI dashboard and a CLI expose the same
pipeline. Execution is verified on curated fixtures; live access is
per-source and reported honestly (see Source Coverage).

## Key Features

- **6 source adapters** - LinkedIn, MyCareersFuture, JobStreet, SEEK, Naukri, We Work Remotely, each behind a shared `JobSource` interface
- **Configurable filters** - YAML keyword and location rules (IT-relevant categories, country exclusions) without code changes
- **Selector health** - offline health checks verify every CSS selector against a captured HTML fixture (`run.py validate-selectors`)
- **Rate limiting & retries** - bounded exponential backoff with jitter; no unbounded scraping
- **Cross-source dedupe** - conservative 4-layer matching (canonical URL, source ID, fingerprint, similarity) with provenance merge
- **Provenance** - `sources`, `source_urls`, `source_job_ids`, `duplicate_source_count` survive merging and every export format
- **Data validation** - per-record quality scoring (0.0-1.0) and a summary scorecard
- **GenAI-ready JSONL** - UTF-8, one valid JSON object per line, deterministic field names, derived `text` line
- **Dashboard** - run/showcase execution, pipeline stage status, metrics, coverage panel, downloads, run history

## Quick Start

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
python run.py demo --source all     # breadth benchmark: six-source card-mode fixture run
python run.py showcase --source all # contest showcase: same sources, detail-mode enrichment
python run.py dashboard             # local dashboard at http://127.0.0.1:8000
```

First run: copy `.env.example` to `.env` (optional proxy credentials; the
pipeline runs without them).

## Architecture

```
                     DASHBOARD / CLI
                            |
                     RUN CONTROLLER
                            |
       +----------+---------+---------+----------+
       |          |         |         |          |
   LinkedIn     MCF      JobStreet   SEEK     Naukri
                                                |
                                      WeWorkRemotely
       +----------+---------+---------+----------+
                            |
                     CANONICAL JOB
                            |
                      NORMALIZATION
                            |
                     CONFIG FILTERS
                            |
                  CROSS-SOURCE DEDUPE
                            |
                     DATA VALIDATION
                            |
                  +---------+---------+
                  |         |         |
                 CSV       JSON      JSONL
                                      |
                                      v
                                  GenAI/RAG
```

Each source adapter owns its parsing and site-specific settings; everything
below the CANONICAL JOB line is shared, source-agnostic pipeline code
(`app/pipeline/`).

## Source Coverage

| Source | Region | Implemented | Fixture | Live |
| --- | --- | --- | --- | --- |
| LinkedIn Jobs | Singapore | yes | verified | blocked (authwall/CAPTCHA) |
| MyCareersFuture SG | Singapore | yes | verified | untested (UNKNOWN) |
| JobStreet SG | Singapore | yes | verified | untested (UNKNOWN) |
| SEEK Australia | Australia | yes | verified | untested (UNKNOWN) |
| Naukri India | India | yes | verified | untested (UNKNOWN) |
| We Work Remotely | U.S. Remote | yes | verified | blocked (challenge) |

Fixture verification means the adapter passes its offline test suite against a
captured HTML fixture. Live status is recorded per source in
`config/capabilities.yaml`; no source claims live verification without a
live test. The capability matrix is printed by `python run.py info`.

## Output

Every run writes four artifacts to its output directory:

- `jobs.csv` - tabular export (19 canonical columns)
- `jobs.json` - structured documents (full provenance included)
- `jobs.jsonl` - GenAI ingestion format, one JSON object per line, with a derived `text` line
- `run_manifest.json` - run metadata: run ID, status, counts, execution mode, quality summary

Two fixture datasets, clearly distinct:

- **Breadth benchmark** (`demo --source all`, `output/demo/`): card mode.
  Demonstrates source breadth and cross-source deduplication. Card mode
  carries only listing-page content, so description/skills coverage is low
  by design (9.1% descriptions / skills, 75.8% dates in the measured run).
- **Contest showcase dataset** (`showcase --source all`, `output/showcase/`):
  detail mode. Same sources, same fixtures, with detail-page enrichment
  where supported: 100% descriptions, 90.9% skills, 97.0% dates in the
  measured run. Reviewer-facing copies in `contest_submission/sample_jobs.*`.

Both are fixture data, never live. The 33 unique records in the showcase
dataset are the same deduplicated set as the benchmark, enriched - they are
not separate scrapes and are never presented as live data.

Example JSONL record:

```json
{"job_id": "...", "job_title": "Software Engineer", "company": "Example Corp",
 "location": "Singapore", "skills": ["Python", "AWS", "Docker"],
 "sources": ["linkedin", "mycareersfuture"], "execution_mode": "fixture",
 "text": "Software Engineer. Example Corp. Singapore. ... Skills: Python, AWS, Docker."}
```

## Selector Retuning

When a site changes markup and a selector health check fails, see
[docs/SELECTOR_RETUNING.md](docs/SELECTOR_RETUNING.md) and run:

```bash
python run.py validate-selectors --source <source_id>
```

## Proxy

Adapters support an optional proxy layer (Webshare / Apify) configured in
`config/sources.yaml` or `.env`. See [docs/PROXY.md](docs/PROXY.md).

## Limitations

- Live access is NOT guaranteed. LinkedIn and We Work Remotely are externally
  blocked (authwall / anti-bot challenge) and are reported as BLOCKED; other
  sources are fixture-verified until independently live-tested.
- This project does not and will not bypass CAPTCHAs, authwalls or anti-bot
  measures, and does not pretend otherwise.
- Multi-source numbers (47 discovered / 33 unique) come from the curated
  fixture showcase, not from live site data.

## Documentation

- [docs/SETUP.md](docs/SETUP.md) - environment setup and configuration
- [docs/SELECTOR_RETUNING.md](docs/SELECTOR_RETUNING.md) - selector health and retuning
- [docs/ADDING_A_SOURCE.md](docs/ADDING_A_SOURCE.md) - adding a new source adapter
- [docs/PROXY.md](docs/PROXY.md) - proxy configuration
- [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) - common issues
- [docs/DEMO.md](docs/DEMO.md) - contest demonstration script
- [docs/COMPETITIVE_BENCHMARK.md](docs/COMPETITIVE_BENCHMARK.md) - feature comparison
- [docs/CONTEST_SUBMISSION.md](docs/CONTEST_SUBMISSION.md) - submission copy
- [docs/RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md) - release gate