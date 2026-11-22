# Setup

## Requirements

- Python 3.11+
- A Chromium install (via Playwright) for the live browser fetcher

## Install

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

`requirements.txt` covers the CLI, the pipeline, the dashboard (FastAPI +
uvicorn) and the test suite.

## Configuration

Configuration lives in `config/`:

| File | Purpose |
| --- | --- |
| `config/sources.yaml` | per-source settings: enabled flag, location, categories, rate limits, proxy flag |
| `config/filters.yaml` | shared filtering: IT categories (include keywords), location country rules |
| `config/capabilities.yaml` | truthful capability matrix: implemented / fixture_tested / live_tested / live_status |
| `config/selectors/<source>.yaml` | CSS selector chains per source, tested by `validate-selectors` |

Copy `.env.example` to `.env` only if you configure a proxy. Credentials in
`.env` are never read by the dashboard API and never exported.

## Verify the install

```bash
python run.py info
python run.py validate-selectors --source linkedin
python run.py demo --source all
python -m pytest -q
```

Expected: the info capability matrix shows 6 implemented sources; all
selector checks pass; the demo completes with final unique jobs > 0; the test
suite passes (260 tests at the time of the contest release).

## Run the dashboard

```bash
python run.py dashboard
# -> http://127.0.0.1:8000
```

The dashboard serves the same pipeline through `/api/run` and `/api/showcase`
and exposes downloads under `/api/outputs/<run_id>/`.

## Execution modes

- `fixture` - runs against curated HTML fixtures in `tests/fixtures/<source>/`.
  Deterministic, offline, no network access. This is the default for demos.
- `live` - runs the real browser fetcher against the live site. Subject to the
  live-status of the source (see `run.py info`); blocked sources report
  BLOCKED and stop according to their retry budget.

