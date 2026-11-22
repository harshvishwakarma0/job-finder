# Competitive Benchmark

How this implementation compares against typical single-purpose scrapers,
based on the characteristics observed during contest research. No competitor
is named; the comparison is against the general class of "basic scraper".

| Category | Basic scraper | This implementation |
| --- | --- | --- |
| Source coverage | One site, hard-coded | 6 adapters behind one `JobSource` interface, 4 regions |
| Configurability | Constants in code | YAML: sources, filters, categories, rate limits, proxy flags |
| Dataset richness | Title/link only | Canonical 19-column model + remote-scope classification + provenance |
| Selector retuning | Rewrite code, pray | Offline health checks against captured fixtures; PASS/FAIL per field |
| Rate limiting | None or naive sleep | Paced delays, bounded concurrency, exponential backoff with jitter, retry budget |
| Deduplication | None (or same-URL only) | 4-layer conservative matching: canonical URL, source ID, fingerprint, similarity (0.85 threshold) with explicit decision trail |
| Provenance | Lost on merge | `sources`, `source_urls`, `source_job_ids`, `duplicate_source_count` survive merging and all export formats |
| Data validation | None | Per-record quality score (0.0-1.0), placeholder/unicode/URL checks, scorecard |
| GenAI output | Raw scraped text | Deterministic UTF-8 JSONL, one object per line, derived `text` line for embedding/RAG |
| Dashboard | None | FastAPI dashboard: run control, pipeline stage status, metrics, coverage, downloads, run history |
| Observability | print() spam | Structured run manifests (run ID, counts, status, mode), run history API, capability matrix |

## Where it goes further than a scraper

1. **A pipeline, not a fetch loop** - normalize -> filter -> dedupe ->
   validate -> export is shared, source-agnostic code; adding a source never
   forks the pipeline.
2. **Deduplication is conservative by design** - identical canonical URLs,
   source IDs and fingerprints merge; merely similar records survive unless
   company + title + location all match above threshold. The decision trail
   (`DuplicateDetector.decisions`) is testable and audited.
3. **Provenance is a first-class field** - merges accumulate rather than
   overwrite, and every export format carries the full source trail.
4. **Selector health as a contract** - a site markup change surfaces as a
   FAIL in a health check before it silently breaks extraction.
5. **Honest verification states** - implemented / fixture-verified /
   live-tested / blocked are recorded separately
   (`config/capabilities.yaml`, `run.py info`). A basic scraper claims
   success; this pipeline reports BLOCKED with a failure reason and stops
   within its retry budget.

## Known gaps (stated honestly)

- Live access is externally blocked for LinkedIn and We Work Remotely; other
  sources are fixture-verified only.
- Fixture quality metrics describe the curated fixture set, not live site
  data (every report is labeled with its execution mode).