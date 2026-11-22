"""Structured logging, stdlib only (PRD section 23).

Output shape: ``TS LEVEL event=... [run_id=...] [source=...] key=value ...``
Log lines are built as ``logger.info("page_loaded", {"page": 3})``.
Never log secrets; adapters are responsible for not passing them.
"""
from __future__ import annotations

import logging
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any

_TIMESTAMP = "%Y-%m-%dT%H:%M:%SZ"
_LEVELS = {"DEBUG": logging.DEBUG, "INFO": logging.INFO, "WARN": logging.WARNING, "WARNING": logging.WARNING, "ERROR": logging.ERROR}

_run_id: ContextVar[str] = ContextVar("run_id", default="-")
_source: ContextVar[str] = ContextVar("source", default="-")


def set_log_context(*, run_id: str | None = None, source: str | None = None) -> None:
    """Bind run/source context for subsequent log lines from this thread."""
    if run_id is not None:
        _run_id.set(run_id)
    if source is not None:
        _source.set(source)


class StructuredFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        parts = [datetime.now(timezone.utc).strftime(_TIMESTAMP), record.levelname, f"event={record.getMessage()}"]
        for key in ("run_id", "source"):
            value = _run_id.get() if key == "run_id" else _source.get()
            if value != "-":
                parts.append(f"{key}={value}")
        if isinstance(record.args, dict):
            parts.extend(f"{k}={v}" for k, v in record.args.items())
        if record.exc_info and record.exc_info[1] is not None:
            parts.append(f"exc={record.exc_info[1]!r}")
        return " ".join(parts)


def setup_logging(level: str = "INFO") -> None:
    """Replace root handlers with a single structured stream handler."""
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(_LEVELS.get(level.upper(), logging.INFO))


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)