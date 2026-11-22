# Demo Script (2-3 minutes)

Every number below is the measured output of the fixture runs at release time
(see `output/benchmark/report.json` and `output/showcase/run_manifest.json`).

## Two datasets - know the difference

- **Breadth benchmark** (`python run.py demo --source all`): six-source,
  card-mode fixture run that demonstrates source breadth and cross-source
  deduplication. Card mode carries only what a listing page shows, so
  description/skills coverage is low by design.
- **Contest showcase dataset** (`python run.py showcase --source all`):
  the same six-source fixture run, but with detail-mode enrichment where the
  fixture supports it, used to demonstrate the quality of the final
  normalized records.

Both are fixture data. Neither is live data.

## 0:00-0:20 - Open the dashboard

```bash
python run.py dashboard
```

Point at http://127.0.0.1:8000. First screen shows the scope strip:

- **6 sources** (LinkedIn, MyCareersFuture, JobStreet, SEEK, Naukri, We Work Remotely)
- **4 regions** (Singapore, Australia, India, U.S. Remote)
- **1 canonical pipeline**

Left panel: Source Coverage with per-region checkmarks and an honest
verification line ("Fixture: READY | Live: BLOCKED / UNKNOWN"); Source Status
shows LIVE BLOCKED for the two externally blocked sources.

## 0:20-0:45 - Show configuration

Open `config/`:

- `config/sources.yaml` - per-source settings (no credentials)
- `config/filters.yaml` - keyword/location rules, no code
- `config/selectors/<source>.yaml` - CSS chains verified offline
- `config/capabilities.yaml` - the truthful capability matrix

## 0:45-1:20 - Run the showcases

Click **Execute Showcase** (or `python run.py demo --source all` in a
terminal). Watch the pipeline stages DISCOVER -> NORMALIZE -> FILTER ->
DEDUPLICATE -> VALIDATE -> EXPORT light up, then the metrics card fills.

Measured result (breadth benchmark, card mode, fixture):

```
LinkedIn 6 | MyCareersFuture 4 | JobStreet 6 | SEEK 5 | Naukri 7 | WeWorkRemotely 8
Total discovered 47 | Filtered 10 | Cross-source dupes 3 | Final unique 33
```

Then run the enriched showcase: `python run.py showcase --source all`.
Same pipeline, same sources, but detail-mode enrichment fills descriptions
and skills from the detail fixtures where supported:

```
CONTEST SHOWCASE DATASET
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

The combined exports land in `output/showcase/` (CSV/JSON/JSONL/manifest).

## 1:20-1:45 - Show metrics

Data quality scorecard (final unique set, fixture):

- Required fields complete: 100%
- Valid URLs: 100%
- IT relevance: 100%
- Average quality score: 1.0/1.0
- Descriptions/skills coverage depend on extraction mode: card mode is
  intentionally sparse (9.1% descriptions/skills - breadth over depth),
  detail mode enriches to 100% descriptions / 90.9% skills
- Valid dates: 75.8% card mode, 97.0% detail mode; the remaining records
  genuinely have no date in their fixture and stay null

## 1:45-2:10 - Open a merged multi-source job

Click any row with multiple sources (Sources column). The detail modal shows
`sources`, `source_urls`, `source_job_ids`, `duplicate_source_count` -
provenance survives merging. In the combined dataset, 3 records are merged
cross-source (fingerprint matches, e.g. the MyCareersFuture/JobStreet
duplicates) and no source URL is lost. Merged records keep both sources, both
URLs and both IDs even after detail-mode enrichment.

## 2:10-2:30 - Download JSONL

Use the download bar (CSV / JSON / JSONL / Manifest), open
`jobs.jsonl`: one valid JSON object per line, UTF-8, deterministic field
names, and a derived `text` line:

```json
{"job_title": "Software Engineer", "company": "Example Corp", "location": "Singapore",
 "sources": ["linkedin"], "execution_mode": "fixture",
 "text": "Software Engineer. Example Corp. Singapore. ... Skills: ..."}
```

Say: this is the GenAI/RAG ingestion format.

## Honesty note

Everything in this demo is fixture-verified. Live access is not guaranteed:
LinkedIn and We Work Remotely are BLOCKED externally and reported as such;
the other sources are fixture-verified until independently live-tested. Do
not claim otherwise during the demo.