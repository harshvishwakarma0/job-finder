# Troubleshooting

## Tests fail

```bash
python -m pytest -q
```

- Check `python --version` (needs 3.11+).
- Reinstall deps: `pip install -r requirements.txt`.
- If a selector-health test fails, the fixture or the selector changed; see
  SELECTOR_RETUNING.md.
- Do not delete or weaken tests to make failures disappear. Diagnose the
  actual regression.

## Selector health FAIL

```bash
python run.py validate-selectors --source <source_id>
```

See [SELECTOR_RETUNING.md](SELECTOR_RETUNING.md). The fixture is the ground
truth; update the selector config, never the test assertions.

## Live run reports BLOCKED

```bash
python run.py demo --source linkedin --execution-mode live
```

BLOCKED means the site answered with an authwall/CAPTCHA/challenge marker
(or a retryable error exhausted the retry budget). This is expected for
LinkedIn and We Work Remotely. The run records `status=blocked` and does not
fabricate records. Options:

- Use fixture mode for demonstrations and development.
- Record the blocked state in `config/capabilities.yaml` (`live_status:
  blocked`) rather than claiming success.
- Do NOT attempt stealth, CAPTCHA solving or anti-bot bypass.

## Dashboard doesn't start

```bash
python run.py dashboard
```

- `fastapi` and `uvicorn` are required (in `requirements.txt`).
- Port in use: `python run.py dashboard --port 8001`.

## Proxy not used

- `proxy.enabled: true` in `config/sources.yaml` AND `APIFY_PROXY_URL` set.
- Logs never print credentials; check the run line for `proxy_status`.
- A proxy does not bypass authwalls or challenges.

## Cross-source dupes behave unexpectedly

`DuplicateDetector` matches in order: canonical URL, source ID, fingerprint,
similarity (threshold 0.85). Distinct roles at the same company with
different locations are deliberately preserved. See the benchmark report in
`output/benchmark/report.json` for a decision breakdown.

## Export files missing

Each run writes `jobs.csv`, `jobs.json`, `jobs.jsonl`, `run_manifest.json`
into its output directory (`output/<run_id>/` or the demo per-source
subdirectory). If a file is missing, check the run status in
`run_manifest.json`; a failed or blocked run may produce none.

## Where do logs go?

Structured logs to stderr with `run_id` and `source` context. Run history is
kept in `output/runs/` (see `app/api/history.py`) and served by
`GET /api/runs`.