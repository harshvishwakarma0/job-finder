"""Run history tracking and persistence manager (Stage D1)."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from app.models.run import RunRecord

logger = logging.getLogger(__name__)


class RunHistoryManager:
    """Manages run history persistence in output/run_history.json and scans manifests."""

    def __init__(self, output_dir: str | Path = "output") -> None:
        self.output_dir = Path(output_dir)
        self.history_file = self.output_dir / "run_history.json"
        self._runs: dict[str, dict[str, Any]] = {}
        self.load_history()

    def load_history(self) -> None:
        """Load history from output/run_history.json and scan manifests in output subdirectories."""
        # 1. Load from output/run_history.json if present
        if self.history_file.exists():
            try:
                data = json.loads(self.history_file.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    for record in data:
                        if isinstance(record, dict) and "run_id" in record:
                            rid = record["run_id"]
                            if rid not in self._runs:
                                self._runs[rid] = record
            except Exception as exc:
                logger.warning("failed_to_load_run_history", {"error": str(exc)})

        # 2. Scan output directory for any run_manifest.json files
        if self.output_dir.exists():
            for manifest_path in self.output_dir.glob("**/run_manifest.json"):
                try:
                    data = json.loads(manifest_path.read_text(encoding="utf-8"))
                    if isinstance(data, dict) and "run_id" in data:
                        run_id = data["run_id"]
                        if run_id not in self._runs or data.get("end_time"):
                            self._runs[run_id] = data
                except Exception:
                    pass

    def save_history(self) -> None:
        """Persist in-memory runs to output/run_history.json."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        ordered = sorted(self._runs.values(), key=lambda r: str(r.get("started_at") or r.get("start_time") or ""), reverse=True)
        try:
            self.history_file.write_text(
                json.dumps(ordered, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:
            logger.warning("failed_to_save_run_history", {"error": str(exc)})

    def add_run(self, run: RunRecord | dict[str, Any]) -> None:
        """Add or update a run record."""
        data = run.model_dump(mode="json") if isinstance(run, RunRecord) else run
        run_id = data.get("run_id")
        if run_id:
            self._runs[run_id] = data
            self.save_history()

    def get_runs(self, limit: int = 50) -> list[dict[str, Any]]:
        """Return recent runs sorted by start_time descending."""
        self.load_history()
        ordered = sorted(self._runs.values(), key=lambda r: str(r.get("started_at") or r.get("start_time") or ""), reverse=True)
        return ordered[:limit]

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        """Return a specific run record by ID."""
        if run_id not in self._runs:
            self.load_history()
        return self._runs.get(run_id)

    def get_latest_run(self) -> dict[str, Any] | None:
        """Return the most recent run record."""
        runs = self.get_runs(limit=1)
        return runs[0] if runs else None


_GLOBAL_HISTORY: RunHistoryManager | None = None


def get_history_manager(output_dir: str | Path = "output") -> RunHistoryManager:
    global _GLOBAL_HISTORY
    if _GLOBAL_HISTORY is None:
        _GLOBAL_HISTORY = RunHistoryManager(output_dir)
    return _GLOBAL_HISTORY
