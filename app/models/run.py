"""Run metadata and summary (PRD sections 21-22)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class RunRecord(BaseModel):
    run_id: str = Field(default_factory=lambda: uuid4().hex[:12])
    source: str = "linkedin"
    location: str | None = None
    execution_mode: str = "live"  # live | fixture
    categories: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    mode: str = "card"  # card | detail
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    finished_at: datetime | None = None
    duration_seconds: float = 0.0
    status: str = "pending"  # pending | success | partial | blocked | failed
    pages_attempted: int = 0
    cards_discovered: int = 0
    records_extracted: int = 0
    records_filtered: int = 0
    duplicates_removed: int = 0
    invalid_records: int = 0
    discovered: int = 0
    normalized: int = 0
    matched: int = 0
    duplicates: int = 0
    invalid: int = 0
    final_records: int = 0
    retries: int = 0
    rate_limit_events: int = 0
    blocking_events: int = 0
    proxy_enabled: bool = False
    proxy_type: str = "none"
    proxy_connectivity_status: str = "not_configured"
    output_files: list[str] = Field(default_factory=list)
    error: str | None = None
    failure_reason: str | None = None
    quality_summary: dict[str, Any] = Field(default_factory=dict)

    def finish(self, status: str, **updates: Any) -> None:
        """Finalize a run: set status, timestamp and any summary counters."""
        self.status = status.lower()
        self.finished_at = datetime.now(timezone.utc)
        if self.started_at:
            self.duration_seconds = round((self.finished_at - self.started_at).total_seconds(), 2)
        for key, value in updates.items():
            setattr(self, key, value)

    def render(self) -> str:
        """Human-readable polished run summary (PRD section 22 & Stage C.7)."""
        def ts(when: datetime | None) -> str:
            return when.astimezone().strftime("%H:%M:%S") if when else "-"

        status_upper = self.status.upper()
        lines = [
            "JOB INTELLIGENCE RUN",
            "-" * 40,
            f"Run ID                 {self.run_id}",
            f"Source                 {self.source.capitalize()}",
            f"Location               {self.location or '-'}",
            f"Execution Mode         {self.execution_mode.upper()}",
            f"Mode                   {self.mode.capitalize()}",
            f"Proxy Status           {self.proxy_type.capitalize()} ({'Enabled' if self.proxy_enabled else 'Disabled'})",
            f"Status                 {status_upper}",
            "",
            f"Pages attempted        {self.pages_attempted}",
            f"Cards discovered       {self.discovered or self.cards_discovered}",
            f"Jobs extracted         {self.records_extracted or self.normalized}",
            f"Duplicates             {self.duplicates or self.duplicates_removed}",
            f"Invalid records        {self.invalid or self.invalid_records}",
            f"Final records          {self.final_records}",
        ]
        if self.retries or self.blocking_events:
            lines.extend([
                f"Retries                {self.retries}",
                f"Blocking events        {self.blocking_events}",
            ])
        if self.failure_reason:
            lines.extend(["", "Reason:", self.failure_reason])
            if status_upper == "BLOCKED":
                lines.append("No fabricated records were generated.")
        if self.output_files:
            lines.extend(["", "Output Files:"])
            for path in self.output_files:
                lines.append(f"  [ok] {path}")
        lines.append("")
        return "\n".join(lines)