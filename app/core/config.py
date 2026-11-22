"""Environment + YAML configuration loading (PRD section 5, 11, 21).

Secrets only come from environment variables (.env), never from YAML.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field


class LocationFilter(BaseModel):
    countries: list[str] = Field(default_factory=list)
    cities: list[str] = Field(default_factory=list)


class CategoryRules(BaseModel):
    include: list[str]
    exclude: list[str] = Field(default_factory=list)
    employment_types: list[str] = Field(default_factory=list)
    workplace_types: list[str] = Field(default_factory=list)


class FiltersConfig(BaseModel):
    categories: dict[str, CategoryRules]
    exclude_title_keywords: list[str] = Field(default_factory=list)
    location: LocationFilter = Field(default_factory=LocationFilter)


class SourceEntry(BaseModel):
    enabled: bool = True
    max_jobs_per_query: int = 250
    max_pages: int = 20
    # source-specific settings (keywords, browser, proxy, timeouts);
    # typed by each adapter via its own settings model
    config: dict[str, Any] = Field(default_factory=dict)


class SourcesConfig(BaseModel):
    sources: dict[str, SourceEntry] = Field(default_factory=dict)


class RateLimitConfig(BaseModel):
    min_delay_seconds: float = 1.5
    max_delay_seconds: float = 4.0
    concurrency: int = 2
    max_retries: int = 3
    backoff_base_seconds: float = 2.0
    jitter_seconds: float = 0.5


class Settings(BaseModel):
    output_dir: Path = Path("output")
    timezone: str = "Asia/Singapore"
    rate_limit: RateLimitConfig = Field(default_factory=RateLimitConfig)


class SkillEntry(BaseModel):
    canonical: str
    aliases: list[str] = Field(default_factory=list)

    @classmethod
    def from_item(cls, item: Any) -> "SkillEntry":
        if isinstance(item, str):
            return cls(canonical=item, aliases=[])
        if isinstance(item, dict):
            return cls(
                canonical=str(item.get("canonical") or ""),
                aliases=[str(a) for a in (item.get("aliases") or [])],
            )
        raise ValueError(f"invalid skill entry item: {item!r}")


class SkillsConfig(BaseModel):
    categories: dict[str, list[SkillEntry]] = Field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SkillsConfig":
        raw_skills = data.get("skills", data)
        if not isinstance(raw_skills, dict):
            return cls()
        categories: dict[str, list[SkillEntry]] = {}
        for cat_name, items in raw_skills.items():
            if isinstance(items, list):
                categories[cat_name] = [SkillEntry.from_item(it) for it in items if it]
        return cls(categories=categories)


class ProjectConfig(BaseModel):
    settings: Settings
    filters: FiltersConfig
    sources: SourcesConfig
    skills: SkillsConfig = Field(default_factory=SkillsConfig)


def load_config(config_dir: str | Path | None = None) -> ProjectConfig:
    """Load settings/filters/sources/skills from YAML plus .env for secrets."""
    load_dotenv()  # ponytail: global dotenv load, fine for a CLI/dashboard app
    base = Path(config_dir or os.environ.get("JOB_INTELLIGENCE_CONFIG_DIR", "config"))
    skills_path = base / "skills.yaml"
    skills_data = _read_yaml(skills_path) if skills_path.exists() else {}
    return ProjectConfig(
        settings=Settings.model_validate(_read_yaml(base / "settings.yaml")),
        filters=FiltersConfig.model_validate(_read_yaml(base / "filters.yaml")),
        sources=SourcesConfig.model_validate(_read_yaml(base / "sources.yaml")),
        skills=SkillsConfig.from_dict(skills_data),
    )


def _read_yaml(path: Path) -> dict[str, Any]:
    with open(path, encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a YAML mapping at the top level")
    return data