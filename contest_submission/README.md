# Job Intelligence - Contest Submission Package

Configurable multi-source job intelligence pipeline: six source adapters,
one canonical pipeline, cross-source deduplication, provenance, and
GenAI-ready exports. Full documentation lives in the project `README.md`
and `docs/`.

## Contents

| File | What it is |
| --- | --- |
| `architecture.png` | pipeline architecture diagram |
| `sample_jobs.csv` | 33 unique jobs, **enriched contest showcase dataset** (detail mode, fixture), tabular export |
| `sample_jobs.json` | same records as structured documents (full provenance) |
| `sample_jobs.jsonl` | GenAI-ready: one valid JSON object per line + derived `text` |
| `sample_run_manifest.json` | aggregate run manifest: showcase quality scorecard **and** the unchanged breadth benchmark for comparison |
| `source_capability_matrix.json` | per-source implementation / fixture / live verification state |
| `demo.md` | 2-3 minute demonstration script |
| `screenshots/` | dashboard overview, showcase result, coverage panel, architecture modal |

## Two datasets

- **Breadth benchmark** (`python run.py demo --source all`): six-source
  card-mode fixture run demonstrating source breadth and cross-source
  deduplication. Description/skills coverage is low by design in card mode.
- **Contest showcase dataset** (`python run.py showcase --source all`,
  used here): the same sources in detail mode, enriching descriptions,
  skills and dates from real fixture content where supported. Both are
  fixture data; neither is live data.

## Verification status

- All artifacts are generated output of the real pipeline in **fixture
  mode** (no live site data).
- 260 tests pass; all six selector health checks pass.
- Live status is reported honestly in `source_capability_matrix.json`:
  LinkedIn and We Work Remotely are externally BLOCKED; the rest are
  fixture-verified until independently live-tested.

## Reproduce

```bash
pip install -r requirements.txt
python run.py demo --source all      # regenerates the breadth benchmark
python run.py showcase --source all  # regenerates the enriched showcase dataset
python tools/contest_benchmark.py    # regenerates output/benchmark
python tools/contest_package.py      # regenerates this folder
```
