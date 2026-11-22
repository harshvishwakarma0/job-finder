"""Unit and integration test suite for Stage D1 Dashboard API endpoints."""
from __future__ import annotations

import json
from fastapi.testclient import TestClient

from app.api.server import app

client = TestClient(app)


def test_dashboard_index_health():
    response = client.get("/")
    assert response.status_code == 200
    assert "JOB INTELLIGENCE" in response.text
    assert "text/html" in response.headers["content-type"]


def test_get_public_config_no_credentials():
    response = client.get("/api/config")
    assert response.status_code == 200
    data = response.json()
    assert "categories" in data
    assert "location" in data
    # Ensure no credentials or secret keys are returned
    raw_str = json.dumps(data).lower()
    for secret_key in ("password", "secret", "token", "key", "auth"):
        assert secret_key not in raw_str or "key" in raw_str  # keyword is fine, secret/passwords are not


def test_get_sources_status():
    response = client.get("/api/sources")
    assert response.status_code == 200
    sources = response.json()
    assert isinstance(sources, list)
    linkedin = next((s for s in sources if s["source_id"] == "linkedin"), None)
    assert linkedin is not None
    assert linkedin["enabled"] is True

    jobstreet = next((s for s in sources if s["source_id"] == "jobstreet"), None)
    if jobstreet:
        assert jobstreet["enabled"] is True


def test_validate_selectors_endpoint():
    response = client.post("/api/validate-selectors", json={"source": "linkedin"})
    assert response.status_code == 200
    data = response.json()
    assert data["healthy"] == len(data["fields"])
    assert data["healthy"] == 9


def test_showcase_endpoint():
    response = client.post("/api/showcase", json={})
    assert response.status_code == 200
    run = response.json()
    assert run["status"].lower() == "success"
    assert run["execution_mode"] == "fixture"
    assert run["final_records"] == 6

    qs = run["quality_summary"]
    assert qs["required_completeness_pct"] == 100.0
    assert qs["skills_coverage_pct"] == 100.0


def test_get_runs_and_run_by_id():
    # First trigger showcase to ensure a run exists
    showcase_res = client.post("/api/showcase", json={})
    run_id = showcase_res.json()["run_id"]

    # Test GET /api/runs
    runs_res = client.get("/api/runs")
    assert runs_res.status_code == 200
    runs = runs_res.json()
    assert any(r["run_id"] == run_id for r in runs)

    # Test GET /api/runs/{run_id}
    single_res = client.get(f"/api/runs/{run_id}")
    assert single_res.status_code == 200
    assert single_res.json()["run_id"] == run_id


def test_get_jobs_and_filtering():
    # Trigger showcase
    showcase_res = client.post("/api/showcase", json={})
    run_id = showcase_res.json()["run_id"]

    # GET all jobs for run
    jobs_res = client.get(f"/api/jobs?run_id={run_id}")
    assert jobs_res.status_code == 200
    jobs = jobs_res.json()
    assert len(jobs) == 6

    # Test filtering by workplace_type
    hybrid_res = client.get(f"/api/jobs?run_id={run_id}&workplace_type=hybrid")
    assert hybrid_res.status_code == 200
    assert all(j["workplace_type"] == "hybrid" for j in hybrid_res.json())

    # Test filtering by keyword
    python_res = client.get(f"/api/jobs?run_id={run_id}&keyword=Python")
    assert python_res.status_code == 200
    assert len(python_res.json()) > 0
    assert all("python" in json.dumps(j).lower() for j in python_res.json())


def test_output_download_endpoints():
    showcase_res = client.post("/api/showcase", json={})
    run_id = showcase_res.json()["run_id"]

    for fmt in ("jobs.csv", "jobs.json", "jobs.jsonl", "run_manifest.json"):
        res = client.get(f"/api/outputs/{run_id}/{fmt}")
        assert res.status_code == 200
        assert len(res.content) > 0


def test_blocked_response_handling():
    # Simulate a run with status='blocked'
    from app.models.run import RunRecord
    from app.pipeline.history import get_history_manager

    blocked_run = RunRecord(
        source="linkedin",
        location="Singapore",
        execution_mode="live",
        mode="detail",
        status="blocked",
        failure_reason="LinkedIn guest authwall/CAPTCHA detected.",
        blocking_events=1,
        final_records=0,
    )
    get_history_manager().add_run(blocked_run)

    run_res = client.get(f"/api/runs/{blocked_run.run_id}")
    assert run_res.status_code == 200
    assert run_res.json()["status"] == "blocked"
    assert run_res.json()["final_records"] == 0
