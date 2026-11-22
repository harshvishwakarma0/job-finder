"""Optional proxy configuration (PRD section 15).

Credentials come from environment variables only and are never logged.
Proxy stays disabled unless APIFY_PROXY_URL is set and the source config
enables it.
"""
from __future__ import annotations

import os
from typing import Any


class RedactedDict(dict):
    """Dict subclass that masks sensitive keys in repr and str."""

    def __repr__(self) -> str:
        safe = {
            k: ("***" if any(s in k.lower() for s in ("password", "token", "secret", "key")) else v)
            for k, v in self.items()
        }
        return repr(safe)

    def __str__(self) -> str:
        return repr(self)


def proxy_config(*, enabled_in_config: bool) -> dict[str, Any] | None:
    """Build a Playwright proxy dict from the environment, or None when disabled."""
    if not enabled_in_config:
        return None
    url = os.environ.get("APIFY_PROXY_URL", "").strip()
    if not url:
        return None
    username = os.environ.get("APIFY_PROXY_USERNAME", "").strip()
    password = os.environ.get("APIFY_PROXY_PASSWORD", "")
    country = os.environ.get("APIFY_PROXY_COUNTRY", "").strip()
    if country and username:
        # Apify convention: append -country-XX to the proxy username
        username = f"{username}-country-{country.upper()}"

    proxy: dict[str, Any] = RedactedDict({"server": url})
    if username:
        proxy["username"] = username
        proxy["password"] = password
    return proxy