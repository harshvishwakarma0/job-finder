# Release Checklist

Contest release gate. Every box must be checked against the actual run before
declaring the submission ready; mark with a date/evidence note, not by faith.

## Automated

- [ ] Full tests pass (`python -m pytest -q`, 260 tests)
- [ ] All selector health checks pass
  - [ ] `python run.py validate-selectors --source linkedin` (9/9)
  - [ ] `python run.py validate-selectors --source mycareersfuture` (10/10)
  - [ ] `python run.py validate-selectors --source jobstreet` (10/10)
  - [ ] `python run.py validate-selectors --source seek` (10/10)
  - [ ] `python run.py validate-selectors --source naukri` (10/10)
  - [ ] `python run.py validate-selectors --source weworkremotely` (9/9)
- [ ] Six-source showcase passes (`python run.py demo --source all`, 33 unique)
- [ ] Export validation passes (`output/benchmark/report.json` export_integrity all ok)
- [ ] JSONL validation passes (every line parses; output/benchmark GenAI audit 0 errors)
- [ ] Provenance audit passes (0 source URLs lost on merge)
- [ ] Dashboard QA passes (page loads, showcase runs, downloads work, no console errors)

## Documentation & claims

- [ ] Source capability matrix accurate (`python run.py info`)
- [ ] README complete and current
- [ ] Architecture diagram exists and matches the code
- [ ] Demo script complete (docs/DEMO.md)
- [ ] Contest submission copy complete (docs/CONTEST_SUBMISSION.md)
- [ ] No credentials committed (.env not in repo, fixtures clean)
- [ ] No unsupported claims (grep for "live scraping", "production-ready", "real-time", "100% live")
- [ ] Known limitations documented (BLOCKED sources, fixture-only metrics)

## Artifacts

- [ ] `contest_submission/` contains generated sample_jobs.csv/json/jsonl,
      run manifest, capability matrix, architecture diagram and screenshots
- [ ] `contest_submission/` contains no credentials, cookies, logs with
      secrets, browser profiles or session data
