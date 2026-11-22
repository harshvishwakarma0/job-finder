from pathlib import Path

import pytest

from app.core.config import FiltersConfig, ProjectConfig, Settings, SourcesConfig, load_config

MINIMAL = {
    "settings.yaml": "output_dir: out\n",
    "filters.yaml": "categories:\n  software_engineering:\n    include: [software engineer]\n",
    "sources.yaml": "sources:\n  linkedin:\n    enabled: true\n",
}


def _write_config(tmp_path: Path) -> Path:
    for name, content in MINIMAL.items():
        (tmp_path / name).write_text(content, encoding="utf-8")
    return tmp_path


def test_load_config_from_directory(tmp_path):
    config = load_config(_write_config(tmp_path))
    assert isinstance(config, ProjectConfig)
    assert config.settings.output_dir == Path("out")
    assert "software_engineering" in config.filters.categories
    assert config.sources.sources["linkedin"].enabled


def test_load_config_env_dir_override(tmp_path, monkeypatch):
    cfg_dir = _write_config(tmp_path)
    monkeypatch.setenv("JOB_INTELLIGENCE_CONFIG_DIR", str(cfg_dir))
    config = load_config(None)
    assert config.filters.categories["software_engineering"].include == ["software engineer"]


def test_missing_config_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_config(tmp_path)


def test_non_mapping_yaml_rejected(tmp_path):
    (tmp_path / "settings.yaml").write_text("- just\n- a\n- list\n", encoding="utf-8")
    (tmp_path / "filters.yaml").write_text("categories: {}\n", encoding="utf-8")
    (tmp_path / "sources.yaml").write_text("sources: {}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="mapping"):
        load_config(tmp_path)


def test_shipped_config_files_parse():
    config = load_config()
    assert config.settings.rate_limit.max_retries == 3
    assert "Singapore" in config.filters.location.countries
    assert "Australia" in config.filters.location.countries
    assert config.sources.sources["linkedin"].enabled


def test_filters_config_defaults():
    cfg = FiltersConfig(categories={})
    assert cfg.categories == {}
    assert cfg.exclude_title_keywords == []
    assert cfg.location.countries == []


def test_settings_defaults():
    assert Settings().output_dir == Path("output")
    assert Settings().rate_limit.concurrency == 2
    assert SourcesConfig().sources == {}