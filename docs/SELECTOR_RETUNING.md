# Selector Retuning

Selectors are the CSS chains that map a site's HTML to the canonical job
fields. They live in `config/selectors/<source>.yaml` and are checked
offline against a captured HTML fixture.

## Health check

```bash
python run.py validate-selectors --source linkedin
```

Output:

```
Selector health check
----------------------------------------
job_card          PASS (9 matches)
...
Selectors healthy: 9/9
```

Each field reports PASS/FAIL and the number of matches in the fixture.

## When a check fails

A site changed markup (class renames, layout moves). Fix, in order:

1. **Inspect the fixture** - `tests/fixtures/<source>/jobs_page.html` is a
   snapshot of the real page structure at capture time.
2. **Update the selector** - edit `config/selectors/<source>.yaml`. Keep
   selectors narrow but resilient: prefer stable wrapper classes over deep
   positional paths.
3. **Re-run the health check** until every field PASSes.
4. **Run the source tests** - `python -m pytest tests/test_<source>.py`
   plus the pipeline-level tests, since parsers depend on the same classes.
5. **Run the full suite** - `python -m pytest -q` before considering the
   change complete.

## Field requirements

Selectors must map at minimum: `job_card`, `title`, `company`, `location`,
`date`, `url`, `description`. Optional fields (`employment_type`,
`workplace_type`, `salary_text`, `post_date`) may be present per source.

## Principles

- A failing selector is a FAIL, never silently skipped.
- Selector health is an offline contract between config and fixture; a PASS
  does not by itself prove live-site behavior (live access is recorded
  separately in `config/capabilities.yaml`).