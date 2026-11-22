# PRD — Job Intelligence Scraper & GenAI-Ready Job Data Pipeline

**Version:** 1.0  
**Status:** Build-ready  
**Primary demo:** LinkedIn IT jobs in Singapore  
**Architecture goal:** Multi-source, configurable, rate-limit-aware, maintainable job-ingestion system  
**Output:** CSV + JSON + JSONL suitable for GenAI/RAG ingestion

## 1. Product Summary

Build a production-style job data ingestion application that can collect current technology job listings from LinkedIn, JobStreet, MyCareerFuture Singapore, Naukri, SEEK Australia, and U.S. remote-hiring job boards. The first fully demonstrated source is LinkedIn Jobs for IT/technology roles in Singapore.

The product must not be a one-off scraper. It must use a **source-adapter architecture** so additional job sites can be added without rewriting orchestration, filtering, normalization, validation, deduplication, or export layers.

The system must emphasize:
- reliable extraction;
- controlled and respectful request pacing;
- easy selector/parser retuning;
- configurable categories and filters;
- normalized data across sources;
- deduplication and data-quality validation;
- CSV, JSON, and JSONL output;
- GenAI-friendly records;
- observability and run summaries;
- professional demo UX;
- safe credential/proxy handling.

## 2. Contest Success Definition

The submission should feel like a small deployable data product rather than a Python scraping script.

The reviewer should quickly understand:
- supported sources;
- category/filter configuration;
- rate-limit and retry behavior;
- selector retuning;
- duplicate handling;
- data validation;
- actual collected data;
- CSV/JSON/JSONL generation;
- GenAI readiness.

Target perception:

> “This is maintainable, configurable, observable job-data infrastructure, with LinkedIn Singapore as the flagship implementation.”

Do not optimize only for scraping volume. Optimize for correctness, maintainability, clear evidence, and trustworthy output.

## 3. Goals

### Primary goals
- Implement a working LinkedIn Singapore IT-job collector.
- Create a reusable source-adapter contract.
- Centralize categories, locations, inclusion/exclusion rules, limits, and output settings.
- Implement controlled concurrency and request pacing.
- Implement bounded retry/backoff and graceful failure.
- Support Apify Proxy integration where appropriate.
- Centralize selectors and extraction rules.
- Implement selector health/validation checks.
- Normalize all sources into one canonical job schema.
- Deduplicate jobs.
- Validate output records.
- Export CSV, JSON, JSONL.
- Produce clear scrape-run summaries.
- Provide a polished local dashboard.
- Provide complete setup and retuning documentation.

### Secondary goals
- Add source adapters for JobStreet, MyCareerFuture, Naukri, SEEK, and U.S. remote boards where technically and legally appropriate.
- Use HTTP/structured endpoints where appropriate instead of forcing browser automation everywhere.
- Persist run metadata.
- Make failures per-source/per-record rather than catastrophic.

### Non-goals
- Bypassing authentication, CAPTCHAs, or access controls.
- Aggressive anti-bot evasion.
- High-frequency harvesting.
- Guaranteeing permanent scrapeability of a source.
- Building a browser fingerprinting/anti-detection framework.
- Fabricating missing fields.

## 4. Product Principles

1. **Source isolation** — source-specific logic stays in adapters.
2. **Configuration over code** — filters/selectors should be retunable without rewriting orchestration.
3. **Graceful degradation** — missing optional fields do not kill a run.
4. **Strict validation** — required fields are checked.
5. **Traceability** — source/provenance is retained.
6. **Deduplicate before export.**
7. **Never fabricate data** — unavailable values are `null`.
8. **Respect website rules and rate limits.**
9. **Prefer stable selectors/data attributes over brittle class chains.**
10. **Make failures diagnosable by humans.**

## 5. Recommended Tech Stack

### Required
- Python 3.11+
- Playwright
- Pydantic
- PyYAML
- python-dotenv
- pandas
- httpx
- tenacity or equivalent bounded retry implementation
- FastAPI
- Jinja2 or lightweight frontend
- pytest

### Optional
- Apify Actor runtime
- Apify Proxy
- SQLite for local run history
- PostgreSQL for production
- structlog or standard structured logging
- orjson

### Browser
Use Playwright Chromium for browser-driven sources. A source adapter may use HTTP, browser automation, or hybrid extraction depending on the source.

## 6. Architecture

```text
                        +---------------------+
                        | Config / Dashboard  |
                        +----------+----------+
                                   |
                                   v
                        +---------------------+
                        |   Run Controller    |
                        +----------+----------+
                                   |
                +------------------+------------------+
                |                  |                  |
                v                  v                  v
          LinkedIn Adapter   JobStreet Adapter   Other Adapters
                |                  |                  |
                +------------------+------------------+
                                   |
                                   v
                        +---------------------+
                        | Raw Job Extraction  |
                        +----------+----------+
                                   v
                        +---------------------+
                        | Normalization       |
                        +----------+----------+
                                   v
                        +---------------------+
                        | Filter Engine       |
                        +----------+----------+
                                   v
                        +---------------------+
                        | Deduplication       |
                        +----------+----------+
                                   v
                        +---------------------+
                        | Quality Validation  |
                        +----------+----------+
                                   |
                 +-----------------+------------------+
                 |                 |                  |
                 v                 v                  v
                CSV               JSON               JSONL
                                                      |
                                                      v
                                                GenAI / RAG
```

## 7. Repository Structure

```text
job-intelligence/
├── app/
│   ├── api/
│   ├── dashboard/
│   ├── core/
│   │   ├── config.py
│   │   ├── logging.py
│   │   ├── rate_limit.py
│   │   ├── retries.py
│   │   └── proxy.py
│   ├── models/
│   │   ├── job.py
│   │   └── run.py
│   ├── pipeline/
│   │   ├── controller.py
│   │   ├── normalize.py
│   │   ├── filter.py
│   │   ├── dedupe.py
│   │   ├── validate.py
│   │   └── export.py
│   ├── sources/
│   │   ├── base.py
│   │   ├── linkedin.py
│   │   ├── jobstreet.py
│   │   ├── mycareersfuture.py
│   │   ├── naukri.py
│   │   ├── seek.py
│   │   └── remote_us.py
│   └── selectors/
│       ├── linkedin.yaml
│       ├── jobstreet.yaml
│       └── ...
├── config/
│   ├── settings.yaml
│   ├── filters.yaml
│   └── sources.yaml
├── output/
├── tests/
│   ├── fixtures/
│   ├── test_normalization.py
│   ├── test_filters.py
│   ├── test_dedupe.py
│   ├── test_validation.py
│   └── test_linkedin_parser.py
├── docs/
│   ├── SETUP.md
│   ├── SELECTOR_RETUNING.md
│   ├── PROXY.md
│   ├── SOURCES.md
│   └── DEMO.md
├── .env.example
├── requirements.txt
├── pyproject.toml
├── README.md
└── run.py
```

## 8. Canonical Job Schema

### Required
```text
job_title
company
location
description_snippet
post_date
url
```

### Recommended extended fields
```text
job_id
source
source_job_id
category
employment_type
workplace_type
salary_min
salary_max
salary_currency
salary_text
skills
country
city
state
scraped_at
canonical_url
raw_post_date
data_quality_score
```

### Example

```json
{
  "job_id": "linkedin:123456789",
  "source": "linkedin",
  "source_job_id": "123456789",
  "job_title": "Software Engineer",
  "company": "Example Pte Ltd",
  "location": "Singapore",
  "description_snippet": "Build and maintain cloud-based software...",
  "post_date": "2026-08-12",
  "url": "https://www.linkedin.com/jobs/view/123456789/",
  "category": "software engineering",
  "employment_type": "full-time",
  "workplace_type": "hybrid",
  "salary_min": null,
  "salary_max": null,
  "salary_currency": null,
  "salary_text": null,
  "skills": ["Python", "AWS", "Docker"],
  "country": "Singapore",
  "city": "Singapore",
  "state": null,
  "scraped_at": "2026-08-12T00:00:00Z",
  "canonical_url": "https://www.linkedin.com/jobs/view/123456789/",
  "raw_post_date": "2 days ago",
  "data_quality_score": 0.96
}
```

Never fabricate salary, skills, employment type, or workplace type.

## 9. Source Adapter Contract

```python
class JobSource(ABC):
    @abstractmethod
    async def search(self, query_config):
        ...

    @abstractmethod
    async def extract(self, context):
        ...

    @abstractmethod
    def normalize(self, raw_job):
        ...

    @abstractmethod
    async def health_check(self):
        ...
```

Each adapter owns source-specific URL construction, pagination/loading, extraction, normalization, selector configuration, and health checks.

Adapters do **not** own global dedupe, filtering, export, orchestration, or canonical schema definitions.

## 10. LinkedIn Singapore Implementation

### Primary demo
- Source: LinkedIn Jobs
- Location: Singapore
- Category: IT / Technology

### Inputs
- keyword/category
- location
- result limit
- date range where available
- workplace type where available
- employment type where available

Example:

```yaml
source: linkedin
location: Singapore
keywords:
  - software engineer
  - backend developer
  - frontend developer
  - full stack developer
  - data engineer
  - devops engineer
  - cloud engineer
limit: 200
```

### Extraction
Minimum:
- title
- company
- location
- description snippet
- post date
- URL

Optional:
- employment type
- workplace type
- salary
- source job ID

### Controlled loading
Use configurable limits:

```yaml
max_jobs_per_query: 250
max_pages: 20
```

Stop when the requested limit is reached, no new jobs appear, pagination is exhausted, the source health check fails, or the error threshold is exceeded.

## 11. Configurable Filtering

Filtering must be independent of scraping.

Example:

```yaml
categories:
  software_engineering:
    include:
      - software engineer
      - software developer
      - backend developer
      - frontend developer
      - full stack developer
  data:
    include:
      - data engineer
      - data scientist
      - analytics engineer
  infrastructure:
    include:
      - devops engineer
      - cloud engineer
      - site reliability engineer
      - platform engineer

exclude:
  title_keywords:
    - salesperson
    - sales executive
    - recruiter

location:
  countries:
    - Singapore
```

New categories must be addable by configuration only.

Filtering order:
1. normalize title/company/location;
2. location filter;
3. include rules;
4. exclude rules;
5. employment/workplace rules;
6. record diagnostic reason.

Example diagnostic:

```json
{"matched": false, "reason": "excluded_keyword", "keyword": "sales"}
```

## 12. Deduplication

Use multiple levels:

1. Canonicalized URL.
2. Source job ID.
3. Cross-source fingerprint using normalized company + title + location, with date only where safe.

Remove tracking parameters/fragments when canonicalizing URLs.

Do not over-merge distinct openings. Debug mode should explain duplicate decisions.

## 13. Data Quality Validation

Required fields:
- job_title non-empty;
- company non-empty;
- location non-empty;
- URL valid;
- post_date parseable or null.

Also validate:
- field lengths;
- placeholder/error text;
- duplicate URL;
- date formats;
- malformed Unicode;
- suspiciously identical records.

Produce a quality score and validation counters.

## 14. Rate Limiting & Retry Strategy

Implement:
- configurable request delay;
- per-source concurrency;
- bounded retries;
- exponential backoff;
- jitter;
- source error budget;
- controlled behavior on 429/403-like responses.

Example:

```yaml
rate_limit:
  min_delay_seconds: 1.5
  max_delay_seconds: 4.0
  concurrency: 2
  max_retries: 3
  backoff_base_seconds: 2
  jitter_seconds: 0.5
```

Do not implement CAPTCHA bypasses, access-control bypasses, or aggressive anti-bot evasion. On repeated rate-limit/blocking responses: log, slow down, retry only within the configured budget, then terminate the affected source gracefully if the threshold is exceeded.

## 15. Proxy Strategy

Support optional Apify Proxy through environment variables:

```text
APIFY_PROXY_URL=
APIFY_PROXY_USERNAME=
APIFY_PROXY_PASSWORD=
APIFY_PROXY_COUNTRY=
```

Abstract proxy handling away from scraper logic. Prefer stable sessions when a consistent source session is useful. Do not aggressively rotate IPs by default.

Proxy use is for controlled source access and geographic routing, not for defeating platform safeguards.

## 16. Browser Session Strategy

Create a reusable browser-context factory.

```yaml
browser:
  headless: true
  locale: en-SG
  timezone_id: Asia/Singapore
  viewport:
    width: 1440
    height: 900
```

Support session reuse, clean CI sessions, optional proxy, configurable timeouts, and local development profiles. Never commit cookies or browser profiles.

## 17. Selector Architecture

Selectors must be isolated from business logic.

Example:

```yaml
linkedin:
  job_card:
    - "[data-job-id]"
    - ".base-search-card"
  title:
    - "h3.base-search-card__title"
  company:
    - "h4.base-search-card__subtitle"
  location:
    - ".job-search-card__location"
  date:
    - "time"
  url:
    - "a.base-card__full-link"
```

Preference order: stable IDs/data attributes, semantic attributes, stable classes, then structural selectors only as a last resort.

## 18. Selector Retuning Tool

Provide:

```bash
python run.py validate-selectors --source linkedin
```

Example:

```text
LinkedIn selector health check
────────────────────────────────
job_card       PASS
title          PASS
company        PASS
location       PASS
description    PASS
post_date      PASS
url            PASS

7/7 selectors healthy
```

On failure, report field, tested selectors, match count, and the exact selector config file to edit.

Also create `docs/SELECTOR_RETUNING.md` with a repeatable workflow:
1. reproduce failure;
2. inspect element;
3. update selector config;
4. run parser fixture/selector validation;
5. run a limited live check;
6. redeploy.

## 19. Extraction Fallback Strategy

For each field:

```text
primary selector
  -> fallback selector
  -> semantic/text extraction
  -> safe null
```

Optional-field failure must not crash the crawl. Required-field failures are counted and logged.

## 20. HTTP vs Browser Strategy

Each adapter chooses the least-complex reliable extraction method permitted for that source. Use HTTP for appropriate structured pages/endpoints, Playwright when rendering is required, and hybrid approaches when useful.

Document the method choice per source.

## 21. Run Controller

CLI examples:

```bash
python run.py
python run.py --source linkedin --location Singapore --category software_engineering
python run.py --source linkedin --location Singapore --all-categories
python run.py --config config/filters.yaml
python run.py --dry-run
python run.py validate-selectors --source linkedin
python run.py validate-output output/jobs.json
```

Controller responsibilities:
1. load config;
2. initialize logging;
3. select enabled sources;
4. initialize proxy/browser;
5. run source searches;
6. collect raw records;
7. normalize;
8. filter;
9. deduplicate;
10. validate;
11. export;
12. print run summary;
13. persist run metadata.

## 22. Run Summary

Every run ends with a human-readable report:

```text
JOB INTELLIGENCE RUN
────────────────────────────────────
Source             LinkedIn
Location           Singapore
Categories         8
Started            21:31:04
Finished           21:33:42

Discovered         231
Normalized         226
Matched            194
Duplicates          17
Invalid              5
Final records      177

Validation
  Required fields  177/177
  Valid URLs       177/177
  Valid dates      172/177

Output
  ✓ jobs.csv
  ✓ jobs.json
  ✓ jobs.jsonl

Status: SUCCESS
```

## 23. Observability

Logs should expose run ID, source, query, page, retry, selector failure, parse error, validation error, and deduplication context. Never log secrets, cookies, proxy passwords, or tokens.

Example:

```text
2026-08-12T21:31:14Z INFO source=linkedin event=page_loaded page=3
2026-08-12T21:31:16Z INFO source=linkedin event=jobs_extracted count=25
2026-08-12T21:31:18Z WARN source=linkedin event=retry reason=429 attempt=1
```

## 24. Export Formats

### CSV
One normalized row per job.

Recommended columns:

```text
job_id
source
job_title
company
location
description_snippet
post_date
employment_type
workplace_type
salary_min
salary_max
salary_currency
skills
url
scraped_at
category
data_quality_score
```

### JSON
Array of normalized records.

### JSONL
One canonical job per line; primary GenAI ingestion representation.

## 25. GenAI Readiness

JSONL must be UTF-8, deterministic, valid JSON, one job per line, normalized, provenance-aware, and free of browser/UI noise. Null is used for unavailable data.

Optionally support a derived `text` field for embeddings/RAG:

```text
{job_title}. {company}. {location}. {description_snippet}. Skills: ...
```

This derived field should be optional and must not alter the canonical schema.

## 26. Dashboard

Build a small polished local dashboard, not a giant SaaS product.

### Controls
- source dropdown;
- country/location;
- category;
- keyword;
- result limit;
- date filter;
- workplace type;
- employment type;
- Start;
- Stop;
- Dry Run;
- Validate Selectors.

### Metrics
- discovered;
- matched;
- duplicates;
- invalid;
- final;
- duration;
- status.

### Output controls
- Download CSV;
- Download JSON;
- Download JSONL.

### Recent runs
Show timestamp, source, location, records, duration, and status.

The visual story should be:

```text
CONFIGURE → SCRAPE → NORMALIZE → FILTER → DEDUP → VALIDATE → EXPORT
```

## 27. Source Roadmap

### Phase 1 — must be excellent
- LinkedIn;
- Singapore;
- IT categories;
- CSV/JSON/JSONL;
- selector health;
- configurable filters;
- proxy support;
- retry/backoff;
- dedupe;
- validation;
- dashboard.

### Phase 2
- MyCareerFuture Singapore;
- JobStreet;
- Naukri;
- SEEK Australia.

### Phase 3
- U.S. remote job boards.

Every source implements the same adapter contract.

## 28. Testing Requirements

### Unit tests
Test normalization, location/date parsing, salary parsing, category matching, excludes, URL canonicalization, duplicate detection, and schema validation.

### Parser fixture tests
Store representative HTML fixtures and verify:

```text
fixture HTML → source parser → canonical Job
```

This is mandatory for selector retuning.

### Integration test
Use a tiny controlled live LinkedIn run only where appropriate; do not require full live crawling in every CI run.

## 29. Failure Handling

- One malformed record: skip + log + continue.
- One page failure: retry under policy.
- Repeated blocking: slow/stop affected source.
- One source failure: unrelated sources continue.
- Export error: preserve run metadata/data long enough to diagnose/retry/report.

## 30. Security

Never commit tokens, proxy credentials, cookies, passwords, or browser session data.

`.gitignore` should include:

```text
.env
.venv/
__pycache__/
storage/
playwright/.cache/
output/private/
*.log
```

## 31. Documentation

README sections:
1. overview;
2. architecture;
3. supported sources;
4. environment setup;
5. installation;
6. configuration;
7. LinkedIn Singapore usage;
8. proxy setup;
9. rate-limit strategy;
10. selector retuning;
11. output formats;
12. GenAI usage;
13. adding a source;
14. troubleshooting;
15. legal/ethical usage note.

Additional docs:
- `docs/SETUP.md`
- `docs/PROXY.md`
- `docs/SELECTOR_RETUNING.md`
- `docs/SOURCES.md`
- `docs/ADDING_A_SOURCE.md`
- `docs/TROUBLESHOOTING.md`

## 32. AI IDE Build Instructions

Implement incrementally. Do not generate the whole project as one giant file.

### Stage A — Foundation
Create project structure, package config, environment/config loader, Pydantic models, logging, CLI, and source interface.

### Stage B — Core Pipeline
Implement normalization, filtering, dedupe, validation, export, and tests.

### Stage C — LinkedIn
Implement browser context, proxy manager, selectors, extractor, controlled pagination/loading, retry/backoff, and health check.

### Stage D — Selector Health
Implement selector validation, fallbacks, fixtures, and health report.

### Stage E — Dashboard
Implement configuration UI, run controls, progress, metrics, and output links.

### Stage F — Additional Sources
Add one adapter at a time without rewriting core pipeline.

### Stage G — Packaging
Finish README, docs, sample outputs, architecture diagram, screenshots, and demo procedure.

## 33. AI IDE Coding Rules

- Do not create one giant file.
- Define interfaces/models before source adapters.
- Add tests with each non-trivial module.
- Never hard-code credentials.
- Never scatter selectors through business logic.
- Never fabricate missing job data.
- Keep source-specific logic isolated.
- Do not silently swallow exceptions.
- Avoid unnecessary dependencies.
- Do not implement anti-bot bypass features.
- Run tests after each major stage.
- Keep changes small and reviewable.

## 34. Acceptance Criteria

### LinkedIn demo
- [ ] Singapore is configurable.
- [ ] IT categories are configurable.
- [ ] Multiple jobs can be collected.
- [ ] Required fields are populated when available.
- [ ] URLs are valid.
- [ ] Loading/pagination is controlled.
- [ ] Duplicate URLs are removed.
- [ ] Invalid records are counted.
- [ ] Run summary is generated.

### Configurability
- [ ] New category requires no code change.
- [ ] Include/exclude filters are configurable.
- [ ] Location and result limits are configurable.
- [ ] Rate limits are configurable.

### Reliability
- [ ] Bounded exponential backoff.
- [ ] Controlled behavior on 429/403-like responses.
- [ ] Bad records do not crash a run.
- [ ] One failed source does not crash unrelated sources.
- [ ] Logs provide source/run context.

### Maintainability
- [ ] Shared source interface.
- [ ] Isolated selector configuration.
- [ ] Selector health command.
- [ ] Parser fixtures.
- [ ] Core unit tests.

### Output
- [ ] CSV works.
- [ ] JSON works.
- [ ] JSONL works.
- [ ] JSONL is clean and GenAI-friendly.
- [ ] Source/provenance retained.

### Professional quality
- [ ] README complete.
- [ ] `.env.example` exists.
- [ ] Dashboard works locally.
- [ ] Architecture diagram exists.
- [ ] Demo is repeatable.
- [ ] No credentials committed.

## 35. Contest Demonstration Plan

### Demo 1 — Configuration
Show source, Singapore, IT, keywords, and result limit.

### Demo 2 — Live run
Show searching, loading, extraction, normalization, filtering, dedupe, validation, export.

### Demo 3 — Results
Show a real data table containing required fields and optional useful fields when present.

### Demo 4 — GenAI
Open the JSONL output.

### Demo 5 — Selector retuning
Show selector validation and a repair workflow.

### Demo 6 — Extensibility
Show independent source adapters and that the controller does not change when another source is added.

## 36. Competitive Differentiators

The build should visibly exceed typical contest entries in:

### Data quality
Validated/normalized records, not raw scraped rows.

### Explainable filtering
Optional reason codes for inclusion/exclusion.

### Deduplication
URL, source ID, and conservative cross-source fingerprinting.

### Selector health
Explicit validation command instead of only a README.

### Config-first design
Categories and filters can change without editing scraper code.

### Source adapters
Adding a source does not require rewriting orchestration.

### GenAI-ready JSONL
Clean records with provenance.

### Observability
Counts, errors, retries, duration, and final record totals.

### Dashboard
A reviewer can operate the system rather than inspect code only.

### Responsible reliability
Controlled rate limiting and bounded retries instead of aggressive blocking evasion.

## 37. Demo Dataset Quality Targets

Do not chase an arbitrary job-count headline. Prioritize:
1. real-looking records;
2. complete required fields;
3. unique jobs;
4. valid URLs;
5. normalized dates;
6. useful descriptions;
7. low duplicate rate;
8. consistent schema.

A smaller clean dataset is better than a larger malformed one.

## 38. Delivery Package

```text
job-intelligence/
├── source code
├── tests
├── config examples
├── demo outputs
│   ├── sample_jobs.csv
│   ├── sample_jobs.json
│   └── sample_jobs.jsonl
├── screenshots
├── README.md
├── architecture diagram
├── setup guide
├── proxy guide
├── selector retuning guide
└── source adapter guide
```

## 39. Definition of Done

A fresh machine must be able to:

```text
1. clone/download project
2. create virtual environment
3. install dependencies
4. configure environment variables
5. run selector validation
6. run LinkedIn Singapore IT scrape
7. see progress
8. receive run summary
9. inspect CSV
10. inspect JSON
11. inspect JSONL
12. launch dashboard
13. change category configuration
14. rerun without modifying source code
```

## 40. Build Order

```text
FOUNDATION
   ↓
MODELS
   ↓
CONFIG
   ↓
PIPELINE
   ↓
FILTER
   ↓
DEDUPE
   ↓
VALIDATION
   ↓
EXPORT
   ↓
LINKEDIN ADAPTER
   ↓
RATE LIMIT + RETRIES
   ↓
PROXY
   ↓
SELECTOR HEALTH
   ↓
TEST FIXTURES
   ↓
DASHBOARD
   ↓
ADDITIONAL SOURCES
   ↓
DOCUMENTATION
   ↓
CONTEST DEMO
```

Do not begin by creating six scrapers. Make the core pipeline excellent, then plug sources into it.

## 41. Recommended Contest Positioning

> **Configurable Multi-Source Job Intelligence Pipeline**
>
> A production-oriented Python job-ingestion system with a fully demonstrated LinkedIn Singapore IT collector, source adapters, configurable category filters, controlled rate limiting, proxy support, selector health checks, normalization, deduplication, validation, and GenAI-ready CSV/JSON/JSONL exports.

Avoid claims such as “undetectable”, “bypass”, “anti-ban”, “guaranteed scraping”, or “unlimited jobs”. The strongest submission is technically credible, verifiable, and maintainable.

## 42. First AI IDE Prompt

Use this as the initial implementation command to your AI IDE:

> Read `PRD.md` completely before writing code.
>
> Build the project incrementally according to the PRD. Do not implement the whole system in one pass.
>
> Start with:
> 1. project structure;
> 2. Python package configuration;
> 3. environment/config loader;
> 4. Pydantic canonical Job and Run models;
> 5. logging;
> 6. source adapter interface;
> 7. normalization layer;
> 8. configurable filter engine;
> 9. URL/source-ID/cross-source deduplication;
> 10. validation;
> 11. CSV/JSON/JSONL export;
> 12. unit tests for each core component.
>
> Stop after the foundation and core pipeline are implemented and tested. Do not implement live scraping yet.
>
> Follow the PRD architecture and rules exactly. Keep source-specific logic out of the core pipeline. Never hard-code credentials or selectors into business logic. Add clear type hints, error handling, logging, and tests. At the end, run the test suite and report what passed, what failed, and what remains before implementing the LinkedIn adapter.
