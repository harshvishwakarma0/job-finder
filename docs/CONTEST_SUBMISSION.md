# Contest Submission

## Title

**Job Intelligence** - configurable multi-source job data pipeline.

## One-line Value Proposition

> A configurable multi-source job intelligence pipeline with cross-source
> deduplication, full provenance, and GenAI-ready exports - verified on
> fixtures, honest about live access.

## What It Does

Job Intelligence ingests job listings from six sources across four regions
(LinkedIn, MyCareersFuture and JobStreet for Singapore, SEEK for Australia,
Naukri for India, and We Work Remotely for U.S. remote roles). Every adapter
feeds one canonical job model, so all downstream logic - normalization,
configurable filtering, cross-source deduplication, data-quality validation
and export - is shared, source-agnostic code.

The same pipeline is exposed by a CLI and a FastAPI dashboard. Runs produce
CSV, JSON and GenAI-ready JSONL exports plus an auditable run manifest, and
the dashboard lets you execute runs, watch pipeline stages, inspect merged
records with full provenance, and download every artifact.

## Why It Is Different

- **Source adapters** - a clean `JobSource` interface means a new site is a
  new adapter, not a fork of the pipeline.
- **Configurable filters** - IT relevance, categories and country rules are
  YAML, not code.
- **Data quality** - every record is scored 0.0-1.0; placeholders, malformed
  URLs and bad unicode are flagged, and a scorecard is exported per run.
- **Cross-source dedupe** - four conservative layers (canonical URL, source
  ID, fingerprint, similarity threshold) with a testable decision trail.
- **Provenance** - `sources`, `source_urls`, `source_job_ids` and
  `duplicate_source_count` survive merging and every export format; no source
  URL disappears.
- **GenAI readiness** - deterministic UTF-8 JSONL, one valid object per line,
  with a derived `text` line built for embedding and RAG.

## Demonstration

Two fixture datasets, kept deliberately distinct:

### Breadth benchmark - `python run.py demo --source all`

Six-source card-mode fixture run that demonstrates source breadth and
cross-source deduplication. Measured: 47 records discovered across the six
sources, 10 filtered by configuration, 3 cross-source duplicates merged,
**33 final unique jobs** with 100% required field completeness and 100%
valid URLs. Card mode carries only listing-page content, so
description/skills coverage (9.1%) is low by design - this dataset is about
breadth, not depth.

### Contest showcase dataset - `python run.py showcase --source all`

The same six sources and fixtures run in detail mode, where the fixture
system supports it, to demonstrate the quality of the final normalized
records. Measured:

```
Final records:           33
Required fields:         100.0%
Descriptions:            100.0%
Skills coverage:         90.9%
Valid URLs:              100.0%
Valid dates:             97.0%
Unique URLs:             100.0%
IT relevance:            100.0%
Average quality:         1.00
```

Dates and skills are only populated from actual fixture content: 3 of 33
records have no extractable skills, and 1 record's fixture contains no date
at all - those fields stay null rather than being invented. The combined
exports (CSV/JSON/JSONL/manifest) land in `output/showcase/` and the
reviewer-facing copies live in `contest_submission/sample_jobs.*` with a
`sample_run_manifest.json` that carries both this dataset's metrics and the
unchanged breadth benchmark for comparison.

The dashboard runs the same pipeline in the browser. 260 tests pass (258
original + 2 locking the enriched showcase), and all selector health checks
(9-10 fields per source) pass against captured fixtures.

## Reliability

- Bounded retries with exponential backoff and jitter; paced rate limiting.
- Selector health checks catch site markup changes before they break extraction.
- External blocks are handled gracefully: a run that hits an authwall or
  challenge reports `status: blocked` with a failure reason and never
  fabricates records.
- No stealth, CAPTCHA solving, fingerprint spoofing or anti-bot bypass is
  used or claimed.

## Limitations

Stated explicitly, because they are part of the design:

- Live access is **not** guaranteed. LinkedIn and We Work Remotely are
  externally blocked (authwall / anti-bot challenge) and are reported as
  BLOCKED. The remaining sources are fixture-verified until independently
  live-tested.
- All demonstrated metrics are fixture-mode measurements, labeled as such.
- Fixture quality metrics describe the curated fixture set, not live site
  data.