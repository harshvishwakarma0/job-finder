"""End-to-end core pipeline: raw records -> exports (PRD sections 21-22)."""
from app.pipeline.dedupe import DuplicateDetector
from app.pipeline.export import export_all
from app.pipeline.filter import FilterEngine
from app.pipeline.normalize import normalize_job
from app.pipeline.validate import validate_all
from app.core.config import FiltersConfig


def test_end_to_end_pipeline(raw_jobs, sample_jobs, tmp_path):
    # pipeline runs on the pre-built sample (which includes one cross-source dupe)
    normalized = sample_jobs
    assert len(normalized) == 5

    filters = FilterEngine(FiltersConfig(
        categories={
            "software_engineering": {"include": ["software engineer"]},
            "data": {"include": ["data engineer"]},
        },
        exclude_title_keywords=["sales executive"],
    ))
    kept, matched = [], 0
    for job in normalized:
        decision = filters.apply(job)
        if decision.matched:
            matched += 1
            kept.append(job)
    # SWE + SWE canonical-dup + cross-source SWE + Data Engineer (js copy matches too);
    # Sales Executive hits no category and is dropped at the include step.
    assert matched == 4

    detector = DuplicateDetector(debug=True)
    deduped = [job for job in kept if not detector.check(job).duplicate]
    assert len(deduped) == 2  # fingerprint dedupes the jobstreet copy

    report = validate_all(deduped)
    assert report.valid == 2
    for job in deduped:
        assert job.data_quality_score == 1.0

    paths = export_all(deduped, tmp_path, prefix="jobs")
    assert all(p.exists() for p in paths.values())

    import json

    lines = [json.loads(line) for line in paths["jsonl"].read_text(encoding="utf-8").strip().split("\n")]
    assert len(lines) == 2
    assert {line["source"] for line in lines} == {"linkedin"}


def test_malformed_record_skipped_not_fatal():
    bad = {"title": None, "company": "X", "location": "SG", "url": "https://x.io/job/bad"}
    with _raises_value_error():
        normalize_job(bad, source="linkedin")


def _raises_value_error():
    from contextlib import contextmanager

    @contextmanager
    def helper():
        try:
            yield
        except ValueError:
            pass
        else:
            raise AssertionError("expected ValueError")
    return helper()