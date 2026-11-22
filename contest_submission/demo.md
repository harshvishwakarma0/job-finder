# Demo (2-3 minutes)

Full script: see `docs/DEMO.md` in the repository root.

## Quick sequence

1. `python run.py dashboard` -> scope strip: 6 sources, 4 regions, 1 pipeline.
2. Show `config/` (sources.yaml, filters.yaml, selectors/, capabilities.yaml).
3. Explain the two datasets: `python run.py demo --source all` is the
   **breadth benchmark** (card mode); `python run.py showcase --source all`
   is the **contest showcase dataset** (detail-mode enrichment, used for
   `sample_jobs.*` here). Both are fixture data.
4. Showcase metrics: 47 discovered, 10 filtered, 3 cross-source dupes,
   **33 final unique jobs**, 100% required fields, 100% descriptions,
   90.9% skills, 97.0% valid dates, 100% valid URLs, quality 1.0/1.0.
5. Open a merged record: `sources`, `source_urls`, `source_job_ids` visible
   and intact after enrichment.
6. Download `jobs.jsonl` and show the GenAI-ready structure with the derived
   `text` line.

Everything shown is fixture-verified. Live access is not guaranteed and is
reported per source (LinkedIn and We Work Remotely are BLOCKED).
