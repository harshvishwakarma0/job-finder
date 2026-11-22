# Adding a Source

A new source is one adapter + one selector config + one fixture + tests.
The shared pipeline (normalize/filter/dedupe/validate/export) needs no
changes.

## Steps

### 1. Adapter

Create `app/sources/<source_id>.py`. Subclass `JobSource` from
`app/sources/base.py`:

- `source_id` - unique lowercase id
- `__init__` - accept `settings`, `selectors`, `rate_limit`,
  `max_jobs_per_query`, `max_pages`, `fetcher`
- `async search(query) -> list[RawJobDict]` - page fetch + parse
- `normalize(record) -> Job` - map raw dict to the canonical `Job` model
  (via the shared `normalize_job` in `app/pipeline/normalize.py`)

Put HTML parsing in a sibling `app/sources/<source_id>_parser.py` that takes
HTML strings (this keeps parsing testable without a browser).

### 2. Selector config

`config/selectors/<source_id>.yaml` - one or more CSS chains per field
(mirror an existing source's file).

### 3. Source config

Add an entry to `config/sources.yaml` with `enabled`, `location`, and
`config` settings. Add `config/capabilities.yaml` entries with
`implemented: true`, `fixture_tested`, and `live_status` set honestly
(use `unknown` until a live test exists).

### 4. Fixture

Capture real page HTML to `tests/fixtures/<source_id>/jobs_page.html`
(after the site loads normally in a browser). The fixture is the contract for
selector health checks. Do not include cookies, credentials or session data.

### 5. Tests

Create `tests/test_<source_id>.py` mirroring `tests/test_weworkremotely.py`:
parser tests, adapter tests with `SmartFakeFetcher`, a selector health test,
and a dedupe test for cross-source interaction.

### 6. Wire up

- `run.py` - `_adapter_factory` / `cmd_demo` fixture branch / `cmd_info`
  display order / name map
- `app/api/server.py` - `/api/run` fixture branch and `name_map`
- `app/api/static/index.html` - name map in `loadSources`/`loadCoverage`
  if the dashboard should render it

### 7. Verify

```bash
python run.py validate-selectors --source <source_id>
python -m pytest tests/test_<source_id>.py -q
python -m pytest -q
```

## Convention checklist

- No credentials or secrets in fixtures, config or tests
- `live_status` reflects reality; fixture verification never implies live
  access
- No anti-bot bypass code, ever