"""Proxy config from environment (PRD section 15) - no credentials in code or logs."""
import pytest

from app.core.proxy import proxy_config


def test_disabled_by_default():
    assert proxy_config(enabled_in_config=False) is None


def test_enabled_without_env_is_none(monkeypatch):
    monkeypatch.delenv("APIFY_PROXY_URL", raising=False)
    assert proxy_config(enabled_in_config=True) is None


def test_enabled_with_env(monkeypatch):
    monkeypatch.setenv("APIFY_PROXY_URL", "http://proxy.example.com:8000")
    monkeypatch.setenv("APIFY_PROXY_USERNAME", "user-123")
    monkeypatch.setenv("APIFY_PROXY_PASSWORD", "hunter2")
    proxy = proxy_config(enabled_in_config=True)
    assert proxy == {
        "server": "http://proxy.example.com:8000",
        "username": "user-123",
        "password": "hunter2",
    }


def test_country_appended_to_username(monkeypatch):
    monkeypatch.setenv("APIFY_PROXY_URL", "http://proxy.example.com:8000")
    monkeypatch.setenv("APIFY_PROXY_USERNAME", "user-123")
    monkeypatch.setenv("APIFY_PROXY_PASSWORD", "pw")
    monkeypatch.setenv("APIFY_PROXY_COUNTRY", "sg")
    proxy = proxy_config(enabled_in_config=True)
    assert proxy["username"] == "user-123-country-SG"


def test_password_never_in_repr():
    import os

    os.environ["APIFY_PROXY_URL"] = "http://proxy.example.com:8000"
    os.environ["APIFY_PROXY_USERNAME"] = "user"
    os.environ["APIFY_PROXY_PASSWORD"] = "sekret-value"
    try:
        proxy = proxy_config(enabled_in_config=True)
        assert "sekret-value" not in repr(proxy)
    finally:
        for key in ("APIFY_PROXY_URL", "APIFY_PROXY_USERNAME", "APIFY_PROXY_PASSWORD"):
            os.environ.pop(key, None)