"""Source capability matrix tests (Stage D4B).

Verifies:
- config/capabilities.yaml parses correctly
- All implemented source entries contain required keys
- live_status values are valid enum values
- GET /api/capabilities returns 200 with correct structure
"""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml


CAPS_PATH = Path(__file__).parent.parent / "config" / "capabilities.yaml"
VALID_LIVE_STATUSES = {"blocked", "unknown", "ready", "disabled"}
REQUIRED_KEYS = {"implemented", "fixture_tested", "live_tested", "live_status", "region"}
EXPECTED_SOURCES = {"linkedin", "mycareersfuture", "jobstreet", "seek", "naukri", "weworkremotely"}


# --- YAML parsing ----------------------------------------------------------

def _load_caps() -> dict:
    with open(CAPS_PATH, encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def test_capabilities_yaml_exists():
    assert CAPS_PATH.exists(), "config/capabilities.yaml must exist"


def test_capabilities_yaml_parses():
    data = _load_caps()
    assert "capabilities" in data, "Top-level key 'capabilities' must be present"
    assert isinstance(data["capabilities"], dict)


def test_all_implemented_sources_present():
    caps = _load_caps()["capabilities"]
    for source in EXPECTED_SOURCES:
        assert source in caps, f"Source '{source}' missing from capabilities.yaml"


def test_required_keys_per_source():
    caps = _load_caps()["capabilities"]
    for source, entry in caps.items():
        for key in REQUIRED_KEYS:
            assert key in entry, (
                f"Source '{source}' missing required key '{key}'"
            )


def test_live_status_valid_values():
    caps = _load_caps()["capabilities"]
    for source, entry in caps.items():
        status = entry.get("live_status")
        assert status in VALID_LIVE_STATUSES, (
            f"Source '{source}' has invalid live_status '{status}'; "
            f"must be one of {VALID_LIVE_STATUSES}"
        )


def test_naukri_fixture_tested():
    caps = _load_caps()["capabilities"]
    naukri = caps.get("naukri", {})
    assert naukri.get("implemented") is True, "Naukri must be implemented"
    assert naukri.get("fixture_tested") is True, "Naukri must have fixture_tested=true"
    assert naukri.get("region") == "India"


def test_linkedin_live_status_blocked():
    caps = _load_caps()["capabilities"]
    linkedin = caps.get("linkedin", {})
    assert linkedin.get("live_status") == "blocked", (
        "LinkedIn live_status must be 'blocked' (authwall/CAPTCHA)"
    )


def test_remote_us_not_implemented():
    caps = _load_caps()["capabilities"]
    remote = caps.get("remote_us", {})
    assert remote.get("implemented") is False, "remote_us must not be implemented yet"
    assert remote.get("live_status") == "disabled"


def test_weworkremotely_implemented():
    caps = _load_caps()["capabilities"]
    wwr = caps.get("weworkremotely", {})
    assert wwr.get("implemented") is True, "We Work Remotely must be implemented"
    assert wwr.get("fixture_tested") is True, "WWR must have fixture_tested=true"
    assert wwr.get("remote") is True, "WWR must be flagged remote"
    assert wwr.get("region") == "United States"


def test_source_groups_defined():
    data = _load_caps()
    groups = data.get("source_groups", {})
    assert "Singapore" in groups, "source_groups must cover Singapore"
    assert "US_REMOTE" in groups, "source_groups must cover US_REMOTE"
    assert "weworkremotely" in groups["US_REMOTE"].get("sources", [])
    assert groups["US_REMOTE"].get("status") == "IMPLEMENTED"


# --- API endpoint ----------------------------------------------------------

@pytest.mark.asyncio
async def test_api_capabilities_endpoint_returns_200():
    """GET /api/capabilities returns HTTP 200 and correct source structure."""
    from httpx import AsyncClient, ASGITransport
    from app.api.server import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/capabilities")

    assert response.status_code == 200, f"Expected 200, got {response.status_code}"
    data = response.json()
    for source in EXPECTED_SOURCES:
        assert source in data, f"Source '{source}' missing from /api/capabilities response"
        entry = data[source]
        assert "live_status" in entry
        assert entry["live_status"] in VALID_LIVE_STATUSES
