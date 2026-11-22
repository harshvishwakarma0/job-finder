"""Deterministic skill extraction and normalization (PRD section 8, Stage C.9).

Uses a centralized technology vocabulary from config/skills.yaml to match
skills in text with token-aware boundary regexes, preserving explicit skills
and avoiding false positive substring matches.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Sequence

from app.core.config import SkillsConfig, load_config

_SKILL_CAP = 50
_PLACEHOLDER = {"n/a", "na", "none", "null", "-", "_", "unknown", "tbd", "to be determined", "not specified"}
_WHITESPACE_RE = re.compile(r"\s+")


def _clean_str(value: Any) -> str | None:
    if value is None:
        return None
    text = _WHITESPACE_RE.sub(" ", str(value)).strip()
    if not text or text.lower() in _PLACEHOLDER:
        return None
    return text



class SkillExtractor:
    """Token-aware vocabulary-based skill matcher and normalizer."""

    def __init__(self, skills_config: SkillsConfig | None = None) -> None:
        if skills_config is None or not skills_config.categories:
            try:
                skills_config = load_config().skills
            except Exception:
                skills_config = SkillsConfig()

        self._canonical_map: dict[str, str] = {}
        self._patterns: list[tuple[re.Pattern[str], str]] = []
        self._build_vocabulary(skills_config)

    def _build_vocabulary(self, skills_config: SkillsConfig) -> None:
        pattern_entries: list[tuple[str, str]] = []

        for category, items in skills_config.categories.items():
            for entry in items:
                canonical = entry.canonical.strip()
                if not canonical:
                    continue
                self._canonical_map[canonical.lower()] = canonical
                pattern_entries.append((canonical, canonical))

                for alias in entry.aliases:
                    alias_clean = alias.strip()
                    if alias_clean:
                        self._canonical_map[alias_clean.lower()] = canonical
                        pattern_entries.append((alias_clean, canonical))

        # Sort patterns by length descending so longer phrases match first if overlapping
        pattern_entries.sort(key=lambda x: len(x[0]), reverse=True)

        for phrase, canonical in pattern_entries:
            escaped = re.escape(phrase)
            # Replace escaped spaces with \s+ to handle multi-space formatting
            escaped = escaped.replace(r"\ ", r"\s+")
            # Token boundary lookaround matching
            pattern_str = rf"(?<![A-Za-z0-9_#+]){escaped}(?![A-Za-z0-9_#+])"
            regex = re.compile(pattern_str, re.IGNORECASE)
            self._patterns.append((regex, canonical))

    def normalize_skill(self, raw_skill: str) -> str:
        """Map a skill string to its canonical vocabulary representation if known."""
        cleaned = _clean_str(raw_skill)
        if not cleaned:
            return ""
        return self._canonical_map.get(cleaned.lower(), cleaned)

    def extract_skills(
        self,
        description: str | None = None,
        explicit_skills: Sequence[str] | None = None,
    ) -> list[str]:
        """Extract and normalize skills from explicit source list and description text."""
        result: list[str] = []
        seen_lower: set[str] = set()

        # 1. Preserve and normalize explicit source skills first
        if explicit_skills:
            for raw_item in explicit_skills:
                norm = self.normalize_skill(str(raw_item))
                if norm and norm.lower() not in seen_lower:
                    seen_lower.add(norm.lower())
                    result.append(norm)

        # 2. Extract validated skills from description text using token-aware vocabulary
        desc_text = _clean_str(description)
        if desc_text:
            matches: list[tuple[int, str]] = []
            for regex, canonical in self._patterns:
                for match in regex.finditer(desc_text):
                    matches.append((match.start(), canonical))

            # Order description skills by position in text
            matches.sort(key=lambda m: m[0])

            for _start_idx, canonical in matches:
                if canonical.lower() not in seen_lower:
                    seen_lower.add(canonical.lower())
                    result.append(canonical)

        return result[:_SKILL_CAP]


_DEFAULT_EXTRACTOR: SkillExtractor | None = None


def get_default_skill_extractor() -> SkillExtractor:
    global _DEFAULT_EXTRACTOR
    if _DEFAULT_EXTRACTOR is None:
        _DEFAULT_EXTRACTOR = SkillExtractor()
    return _DEFAULT_EXTRACTOR


def reset_default_skill_extractor() -> None:
    global _DEFAULT_EXTRACTOR
    _DEFAULT_EXTRACTOR = None
