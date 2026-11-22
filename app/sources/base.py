"""Source adapter contract (PRD section 9).

Adapters own source-specific URL construction, extraction, normalization,
selectors and health checks. They never touch global dedupe/filter/export.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from app.models.job import Job


class JobSource(ABC):
    """Interface every source adapter must implement."""

    source_id: str = ""

    @abstractmethod
    async def search(self, query_config: dict[str, Any]) -> list[dict[str, Any]]:
        """Run a configured query and return raw job records (pre-normalization)."""

    @abstractmethod
    async def extract(self, context: dict[str, Any]) -> list[dict[str, Any]]:
        """Extract raw records from a page fetch context (pagination/loading)."""

    @abstractmethod
    def normalize(self, raw_job: dict[str, Any]) -> Job:
        """Map one raw record to the canonical Job schema."""

    @abstractmethod
    async def health_check(self) -> bool:
        """Verify the source is reachable and its selectors still match."""