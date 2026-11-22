"""Selector configuration + health checks (PRD sections 17-18).

Selectors live in config/selectors/<source>.yaml with ordered fallback
chains; the first selector in a chain that matches wins.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from bs4 import BeautifulSoup, Tag


class SelectorSet(dict[str, list[str]]):
    """field name -> ordered list of candidate CSS selectors."""


def load_selectors(source: str, config_dir: str | Path = "config") -> SelectorSet:
    path = Path(config_dir) / "selectors" / f"{source}.yaml"
    with open(path, encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    return SelectorSet({name: [str(s) for s in chain] for name, chain in data.items()})


def first_match(root: Tag, chain: list[str], *, attribute: str | None = None) -> str | None:
    """Walk a fallback chain; return the first non-empty text/attribute match."""
    for selector in chain:
        node = root.select_one(selector) if selector else None
        if node is None:
            continue
        if attribute:
            value = node.get(attribute)
        else:
            value = node.get_text(" ", strip=True)
        if value:
            return value.strip()
    return None


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html or "", "html.parser")


def select_chain(soup: BeautifulSoup, chain: list[str]) -> list[Tag]:
    """First selector in the chain with matches decides (fallback semantics)."""
    for selector in chain:
        found = soup.select(selector)
        if found:
            return found
    return []


@dataclass
class FieldHealth:
    field: str
    ok: bool
    matched: int = 0
    selector: str | None = None
    tested: list[str] = field(default_factory=list)


@dataclass
class SelectorHealthReport:
    fields: list[FieldHealth]

    @property
    def healthy(self) -> int:
        return sum(1 for f in self.fields if f.ok)

    def render(self, title: str) -> str:
        lines = [f"{title} selector health check", "-" * 40]
        for f in self.fields:
            lines.append(f"{f.field:<16} {'PASS' if f.ok else 'FAIL'}" + (f" ({f.matched} matches)" if f.ok else ""))
            if not f.ok:
                lines.append("\nFAIL: " + f.field)
                lines.append("\nSelectors tested:")
                for i, sel in enumerate(f.tested, start=1):
                    lines.append(f"{i}. {sel}")
                lines.append("\nMatched:")
                lines.append("0")
                lines.append("\nAction:")
                lines.append("Update config/selectors/linkedin.yaml")
        lines.append("")
        lines.append(f"Selectors healthy: {self.healthy}/{len(self.fields)}")
        return "\n".join(lines)


_JOB_ID_IN_URL = re.compile(r"/jobs/view/(\d+)")


def extract_job_id(card: Tag, url: str | None) -> str | None:
    """Source job ID from card data attributes, else from the job URL."""
    for attr in ("data-job-id", "data-occludable-job-id"):
        value = card.get(attr)
        if value:
            return str(value).strip()
    if url:
        match = _JOB_ID_IN_URL.search(url)
        if match:
            return match.group(1)
    return None


def check_selector_health(html: str, selectors: SelectorSet) -> SelectorHealthReport:
    """PASS when a field's chain matches at least once in the sample HTML."""
    soup = _soup(html)
    report: list[FieldHealth] = []
    for field, chain in selectors.items():
        status = FieldHealth(field=field, ok=False, tested=list(chain))
        for selector in chain:
            matched = len(soup.select(selector))
            if matched:
                status.ok, status.matched, status.selector = True, matched, selector
                break
        report.append(status)
    return SelectorHealthReport(fields=report)